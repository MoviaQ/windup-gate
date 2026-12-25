"""Integration and security tests for the local windup-gate daemon and client."""

import http.client
import json
import os
import signal
import socket
import socketserver
import stat
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, get_args

import pytest

from windup_gate.cli import format_context_block, main
from windup_gate.config import BuiltGate
from windup_gate.gate import Gate
from windup_gate.policy import Policy
from windup_gate.server import (
    GateHTTPServer,
    GateService,
    GateUnixServer,
    LocalDaemonServer,
    _is_socket_active,
    check_health,
    create_server,
    preflight_via_daemon,
    validate_loopback_host,
    validate_loopback_url,
)
from windup_gate.specialists.base import SpecialistRuntimeError
from windup_gate.specialists.tool_hints import ToolHintsSpecialist
from windup_gate.types import (
    _CONTEXT_KINDS,
    _ROUTES,
    ContextItem,
    ContextKind,
    Decision,
    Prediction,
    Request,
    Route,
    SpecialistMode,
    SpecialistOutcome,
    deserialize_decision,
    deserialize_request,
    serialize_decision,
    serialize_request,
)


class _StubRouter:
    labels: tuple[str, ...] = ("code_search", "detect_language", "translate", "other")

    model_version = "stub"

    def __init__(self, label: str = "translate", score: float = 0.9, margin: float = 0.5) -> None:
        self._label = label
        self._score = score
        self._margin = margin

    def predict(self, text: str) -> Prediction:
        return Prediction(
            label=self._label,
            score=self._score,
            margin=self._margin,
            model_version="daemon-stub-router",
            scores={self._label: self._score},
        )


class _StubEnrich:
    name = "code_search"
    mode: SpecialistMode = "enrich"

    def __init__(self, *, delay_seconds: float = 0.0, crash: bool = False) -> None:
        self.delay_seconds = delay_seconds
        self.crash = crash
        self.calls: list[Request] = []

    def can_handle(self, request: Request) -> str | None:
        return None if request.workspace else "missing_workspace"

    def run(self, request: Request) -> SpecialistOutcome:
        self.calls.append(request)
        if self.delay_seconds > 0:
            time.sleep(self.delay_seconds)
        if self.crash:
            raise RuntimeError("unexpected boom")
        return SpecialistOutcome(
            specialist=self.name,
            mode="enrich",
            accepted=True,
            reason="context_ready",
            model_version="stub-enrich-v1",
            context=(
                ContextItem(
                    kind="file_slice",
                    source="stub-grep",
                    path="src/main.py",
                    start_line=1,
                    end_line=3,
                    content="def run(): pass",
                    score=0.95,
                ),
            ),
        )


@contextmanager
def _running_server(
    built: BuiltGate,
    *,
    host: str = "127.0.0.1",
    port: int = 0,
    socket_path: Path | None = None,
    request_timeout: float = 5.0,
    lock_timeout: float = 5.0,
    auth_token: str | None = None,
) -> Iterator[LocalDaemonServer]:
    server = create_server(
        built,
        host=host,
        port=port,
        socket_path=socket_path,
        request_timeout=request_timeout,
        lock_timeout=lock_timeout,
        auth_token=auth_token,
    )
    thread = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
    )
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        thread.join(timeout=3.0)
        server.server_close()


def test_wire_contract_round_trip_for_all_routes(tmp_path):
    req = Request(
        text="Znajdź błąd",
        target_text="Hello",
        requires_history=False,
        workspace=tmp_path.resolve(),
        extra={"trace": "1"},
    )
    assert deserialize_request(serialize_request(req), require_absolute_workspace=True) == req

    pred = Prediction("translate", 0.9, 0.4, "v1", {"translate": 0.9, "other": 0.1})
    item = ContextItem("file_slice", "grep", "a.py", 1, 5, "pass", 0.8)
    decisions = [
        Decision(
            req,
            "local",
            "done",
            handler="detect_language",
            prediction=pred,
            completed=True,
            result={"language": "pl"},
        ),
        Decision(
            req, "enrich", "context_ready", handler="code_search", prediction=pred, context=(item,)
        ),
        Decision(req, "assist", "intent_accepted", handler="translate", prediction=pred),
        Decision(req, "fallback", "low_confidence", prediction=pred, error=None),
    ]
    for decision in decisions:
        assert deserialize_decision(serialize_decision(decision), req) == decision
    assert set(_ROUTES) == set(get_args(Route))
    assert set(_CONTEXT_KINDS) == set(get_args(ContextKind))


def test_loopback_tcp_health_preflight_and_security_guards(tmp_path):
    specialist = _StubEnrich()
    built = BuiltGate(
        gate=Gate(
            _StubRouter("code_search"),
            Policy(min_score=0.6, min_margin=0.15),
            specialists={"code_search": specialist},
        )
    )
    with _running_server(built) as server:
        assert isinstance(server, GateHTTPServer)
        port = server.server_address[1]
        url = server.endpoint

        health = check_health(url=url)
        assert health["status"] == "ok"
        assert health["router_loaded"] is True
        assert health["specialists"] == ["code_search"]

        req = Request("Find run()", workspace=tmp_path)
        decision = preflight_via_daemon(req, url=url)
        assert decision.route == "enrich"
        assert decision.completed is False
        assert decision.context[0].path == "src/main.py"
        assert decision.request == req
        assert len(specialist.calls) == 1

        json_headers = {"Content-Type": "application/json"}
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2.0)
        try:
            # DNS rebinding guard: invalid Host header -> 403.
            conn.request("GET", "/health", headers={"Host": "evil.example:8765"})
            assert conn.getresponse().status == 403

            conn.request("GET", "/unknown")
            assert conn.getresponse().status == 404

            # Anti-CSRF guard: non-JSON Content-Type -> 415.
            conn.request(
                "POST",
                "/preflight",
                body=b'{"text":"hi"}',
                headers={"Content-Type": "text/plain", "Content-Length": "13"},
            )
            assert conn.getresponse().status == 415

            # Malformed Content-Length ("1_0") -> 400.
            conn.request(
                "POST",
                "/preflight",
                body=b"0123456789",
                headers={**json_headers, "Content-Length": "1_0"},
            )
            assert conn.getresponse().status == 400

            conn.request(
                "POST",
                "/preflight",
                body=b"not-json",
                headers={**json_headers, "Content-Length": "8"},
            )
            assert conn.getresponse().status == 400

            # Relative workspace rejected -> 400.
            rel_ws = json.dumps({"text": "ok", "workspace": "relative/path"}).encode("utf-8")
            conn.request(
                "POST",
                "/preflight",
                body=rel_ws,
                headers={**json_headers, "Content-Length": str(len(rel_ws))},
            )
            assert conn.getresponse().status == 400

            # Unknown field rejected -> 400.
            bad_schema = json.dumps({"text": "ok", "unexpected": 1}).encode("utf-8")
            conn.request(
                "POST",
                "/preflight",
                body=bad_schema,
                headers={**json_headers, "Content-Length": str(len(bad_schema))},
            )
            assert conn.getresponse().status == 400

            # Deeply nested JSON (RecursionError) -> 400, not crash.
            nested = (b"[" * 2000) + (b"]" * 2000)
            conn.request(
                "POST",
                "/preflight",
                body=nested,
                headers={**json_headers, "Content-Length": str(len(nested))},
            )
            assert conn.getresponse().status == 400

            # NaN constant and overflowing float literal (1e999 -> inf) rejected -> 400.
            for bad_float_body in (
                b'{"text":"ok","extra":{"x":NaN}}',
                b'{"text":"ok","extra":{"a":1e999}}',
            ):
                conn.request(
                    "POST",
                    "/preflight",
                    body=bad_float_body,
                    headers={**json_headers, "Content-Length": str(len(bad_float_body))},
                )
                assert conn.getresponse().status == 400

            conn.request(
                "POST", "/preflight", headers={**json_headers, "Content-Length": str(10_000_000)}
            )
            assert conn.getresponse().status == 413
        finally:
            conn.close()


def test_server_returns_503_when_busy_and_500_on_internal_error(tmp_path):
    slow = _StubEnrich(delay_seconds=0.3)
    built_slow = BuiltGate(gate=Gate(_StubRouter("code_search"), specialists={"code_search": slow}))
    with _running_server(built_slow, lock_timeout=0.05) as server:
        first_result: list[Decision] = []

        def run_first() -> None:
            first_result.append(
                preflight_via_daemon(
                    Request("Find", workspace=tmp_path), url=server.endpoint, timeout=2.0
                )
            )

        t = threading.Thread(target=run_first)
        t.start()
        time.sleep(0.05)
        second = preflight_via_daemon(
            Request("Find", workspace=tmp_path), url=server.endpoint, timeout=2.0
        )
        t.join(timeout=2.0)
        assert first_result[0].route == "enrich"
        assert second.route == "fallback"
        assert second.reason == "daemon_protocol_error"
        assert second.error is not None and "503" in second.error

    crashing = _StubEnrich(crash=True)
    built_crash = BuiltGate(
        gate=Gate(_StubRouter("code_search"), specialists={"code_search": crashing})
    )
    with _running_server(built_crash) as server:
        decision = preflight_via_daemon(Request("Find", workspace=tmp_path), url=server.endpoint)
        assert decision.route == "fallback"
        assert decision.reason == "daemon_protocol_error"
        assert decision.error is not None and "500" in decision.error


def test_unix_socket_security_live_conflict_relative_workspace_and_cli(
    tmp_path, capsys, monkeypatch
):
    workspace = tmp_path / "repo"
    workspace.mkdir()
    specialist = _StubEnrich()
    built = BuiltGate(
        gate=Gate(_StubRouter("code_search"), specialists={"code_search": specialist})
    )

    # macOS limits AF_UNIX paths to 104 bytes; use a short temp directory under /tmp.
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="wg-") as short_dir:
        sock_path = Path(short_dir) / "gate.sock"
        with _running_server(built, socket_path=sock_path) as server:
            assert isinstance(server, GateUnixServer)
            mode = stat.S_IMODE(os.lstat(sock_path).st_mode)
            assert mode == 0o600
            assert check_health(socket_path=sock_path)["status"] == "ok"

            # Second daemon on the same live socket must fail loudly without unlinking it.
            with pytest.raises(ValueError, match="already listening"):
                create_server(built, socket_path=sock_path)
            assert check_health(socket_path=sock_path)["status"] == "ok"

            # Relative --workspace "." must resolve to an absolute path before sending to daemon.
            monkeypatch.chdir(workspace)
            exit_code = main(
                [
                    "preflight",
                    "Find run()",
                    "--workspace",
                    ".",
                    "--socket",
                    str(sock_path),
                    "--include-context-block",
                ]
            )
            assert exit_code == 0
            payload = json.loads(capsys.readouterr().out)
            assert payload["route"] == "enrich"
            assert payload["request"]["workspace"] == str(workspace.resolve())
            assert specialist.calls[-1].workspace == workspace.resolve()
            assert "src/main.py:1-3" in payload["context_block"]

            # Client refuses to connect to a socket not owned by the current effective UID.
            real_lstat = os.lstat

            def foreign_uid_lstat(path: Any) -> Any:
                st = real_lstat(path)
                if Path(path) == sock_path:
                    return os.stat_result(
                        (
                            st.st_mode,
                            st.st_ino,
                            st.st_dev,
                            st.st_nlink,
                            st.st_uid + 1,
                            st.st_gid,
                            st.st_size,
                            st.st_atime,
                            st.st_mtime,
                            st.st_ctime,
                        )
                    )
                return st

            monkeypatch.setattr("windup_gate.server.os.lstat", foreign_uid_lstat)
            foreign = preflight_via_daemon(Request("hi"), socket_path=sock_path)
            assert foreign.route == "fallback"
            assert foreign.reason == "daemon_unavailable"
            assert foreign.error is not None and "uid" in foreign.error
            monkeypatch.setattr("windup_gate.server.os.lstat", real_lstat)

        assert not sock_path.exists()


def test_serve_cli_subprocess_handles_health_preflight_sigterm_and_lazy_client():
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="wg-cli-") as short_dir:
        sock_path = Path(short_dir) / "gate.sock"
        missing_model = Path(short_dir) / "missing.joblib"
        cfg = Path(short_dir) / "gate.toml"
        cfg.write_text(f'[router]\nmodel = "{missing_model.as_posix()}"\n', encoding="utf-8")

        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "windup_gate",
                "serve",
                "--config",
                str(cfg),
                "--socket",
                str(sock_path),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            deadline = time.monotonic() + 5.0
            while not sock_path.exists() and time.monotonic() < deadline:
                assert proc.poll() is None, proc.stderr.read() if proc.stderr else ""
                time.sleep(0.05)
            assert sock_path.exists()
            health = check_health(socket_path=sock_path)
            assert health["status"] == "ok"
            assert health["router_loaded"] is False

            # Run CLI `preflight --socket` in a subprocess; sklearn/torch must stay unloaded.
            probe = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "import sys; from windup_gate.cli import main; "
                        f"rc = main(['preflight', '--socket', '{sock_path}', '--', '-h']); "
                        "assert rc == 0; "
                        "assert 'sklearn' not in sys.modules and 'torch' not in sys.modules"
                    ),
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            assert probe.returncode == 0, probe.stderr
            decision = json.loads(probe.stdout)
            assert decision["route"] == "fallback"
            assert decision["request"]["text"] == "-h"

            proc.send_signal(signal.SIGTERM)
            proc.wait(timeout=5.0)
            assert proc.returncode == 0
            assert not sock_path.exists()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=3.0)


def test_unix_socket_refuses_to_overwrite_regular_file(tmp_path):
    regular = tmp_path / "not_a_socket"
    regular.write_text("keep me", encoding="utf-8")
    built = BuiltGate(gate=Gate(_StubRouter()))
    with pytest.raises(ValueError, match="non-socket"):
        create_server(built, socket_path=regular)
    assert regular.read_text(encoding="utf-8") == "keep me"


def test_timeout_and_missing_daemon_return_safe_fallback(tmp_path, capsys):
    built = BuiltGate(
        gate=Gate(
            _StubRouter("code_search"),
            specialists={"code_search": _StubEnrich(delay_seconds=0.3)},
        )
    )
    with _running_server(built) as server:
        decision = preflight_via_daemon(
            Request("Find run()", workspace=tmp_path), url=server.endpoint, timeout=0.05
        )
        assert decision.route == "fallback"
        assert decision.reason == "daemon_timeout"
        assert decision.handler is None
        assert decision.completed is False
        assert decision.error is not None

    # Missing daemon via CLI never blocks the user (exit code 0, explicit fallback JSON + stderr).
    missing_sock = tmp_path / "missing.sock"
    assert main(["preflight", "Przetłumacz wiadomość", "--socket", str(missing_sock)]) == 0
    captured = capsys.readouterr()
    fallback = json.loads(captured.out)
    assert fallback["route"] == "fallback"
    assert fallback["reason"] == "daemon_unavailable"
    assert fallback["handler"] is None
    assert fallback["completed"] is False
    assert fallback["request"]["text"] == "Przetłumacz wiadomość"
    assert "Daemon unavailable:" in captured.err


@pytest.mark.parametrize(
    "host",
    ["0.0.0.0", "192.168.1.1", "example.com", "::"],  # noqa: S104 - verifying rejection
)
def test_server_rejects_non_loopback_hosts(host):
    with pytest.raises(ValueError, match="non-loopback"):
        validate_loopback_host(host)


@pytest.mark.parametrize(
    "url",
    [
        "https://127.0.0.1:8765",
        "http://0.0.0.0:8765",
        "http://example.com:8765",
        "http://user:pass@127.0.0.1:8765",
        "http://127.0.0.1:8765?q=1",
    ],
)
def test_client_rejects_non_loopback_or_unsafe_urls(url):
    with pytest.raises(ValueError):
        validate_loopback_url(url)


def test_cli_rejects_conflicting_daemon_flags(tmp_path):
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "preflight",
                "hi",
                "--socket",
                str(tmp_path / "a.sock"),
                "--url",
                "http://127.0.0.1:8765",
            ]
        )
    assert exc.value.code == 2

    with pytest.raises(SystemExit) as exc:
        main(["preflight", "hi", "--socket", str(tmp_path / "a.sock"), "--min-score", "0.5"])
    assert exc.value.code == 2

    with pytest.raises(SystemExit) as exc:
        main(["serve", "--socket", str(tmp_path / "a.sock"), "--port", "8765"])
    assert exc.value.code == 2


@pytest.mark.parametrize(
    "payload",
    [
        {"route": "bogus", "reason": "x"},
        {"route": "fallback", "reason": "x", "completed": True},
        {
            "route": "fallback",
            "reason": "x",
            "handler": None,
            "prediction": None,
            "completed": False,
            "result": None,
            "context": [],
            "error": None,
            "extra_key": 1,
        },
        {
            "route": "fallback",
            "reason": "x",
            "handler": None,
            "prediction": {
                "label": 123,
                "score": 0.9,
                "margin": 0.5,
                "model_version": "v",
                "scores": {"a": 0.9},
                "has_features": True,
                "score_kind": "uncalibrated_probability",
            },
            "completed": False,
            "result": None,
            "context": [],
            "error": None,
        },
        {
            "route": "fallback",
            "reason": "x",
            "handler": None,
            "prediction": {
                "label": "a",
                "score": float("nan"),
                "margin": 0.5,
                "model_version": "v",
                "scores": {"a": 0.9},
                "has_features": True,
                "score_kind": "uncalibrated_probability",
            },
            "completed": False,
            "result": None,
            "context": [],
            "error": None,
        },
    ],
)
def test_deserialize_decision_enforces_strict_schema(payload: dict[str, Any]):
    with pytest.raises(ValueError):
        deserialize_decision(payload, Request("hello"))


def test_unix_socket_fails_closed_on_probe_errors_and_logs_cleanup_warning(monkeypatch, capsys):
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="wg-sec-") as short_dir:
        sock_dir = Path(short_dir) / "run"
        sock_path = sock_dir / "gate.sock"
        built = BuiltGate(gate=Gate(_StubRouter()))
        server = create_server(built, socket_path=sock_path)
        assert isinstance(server, GateUnixServer)
        try:
            assert stat.S_IMODE(os.lstat(sock_dir).st_mode) == 0o700

            # Non-refused OSErrors (e.g. TimeoutError, PermissionError) must fail closed.
            for err in (TimeoutError("timed out"), PermissionError("denied")):
                monkeypatch.setattr(
                    "windup_gate.server.socket.socket.connect",
                    lambda _self, _addr, e=err: (_ for _ in ()).throw(e),
                )
                assert _is_socket_active(sock_path) is True
            monkeypatch.undo()

            # Non-FileNotFoundError during unlink logs a warning to stderr.
            real_unlink = Path.unlink

            def failing_unlink(self: Path, missing_ok: bool = False) -> None:
                if self == sock_path:
                    raise PermissionError("read-only dir")
                real_unlink(self, missing_ok=missing_ok)

            monkeypatch.setattr(Path, "unlink", failing_unlink)
            server.server_close()
            assert "socket cleanup warning" in capsys.readouterr().err
        finally:
            monkeypatch.undo()
            if sock_path.exists():
                sock_path.unlink()


_TOKEN = "test-token-0123456789"  # noqa: S105 - throwaway test fixture


def _raw_status(
    port: int, method: str, path: str, authorization: str | None, **fields: str
) -> tuple[int, str]:
    body = json.dumps({"text": "hi", **fields}).encode() if method == "POST" else None
    headers = {"Content-Type": "application/json"}
    if authorization is not None:
        headers["Authorization"] = authorization
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2.0)
    try:
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        return response.status, response.read().decode("utf-8")
    finally:
        conn.close()


@pytest.mark.parametrize(("method", "path"), [("GET", "/health"), ("POST", "/preflight")])
def test_tcp_token_guards_health_and_preflight(method, path):
    built = BuiltGate(gate=Gate(_StubRouter()))
    with _running_server(built, auth_token=_TOKEN) as server:
        assert isinstance(server, GateHTTPServer)
        port = server.server_address[1]
        for authorization in (None, "Bearer wrong", _TOKEN, f"Bearer {_TOKEN}x", "Bearer \xf3\xff"):
            status, body = _raw_status(port, method, path, authorization)
            assert status == 401
            assert _TOKEN not in body
        assert _raw_status(port, method, path, f"Bearer {_TOKEN}")[0] == 200


def test_client_sends_token_and_fails_open_without_it():
    built = BuiltGate(gate=Gate(_StubRouter()))
    with _running_server(built, auth_token=_TOKEN) as server:
        url = server.endpoint
        assert check_health(url=url, auth_token=_TOKEN)["status"] == "ok"
        ok = preflight_via_daemon(Request("hi"), url=url, auth_token=_TOKEN)
        assert ok.route == "assist"
        for token in (None, "wrong"):
            denied = preflight_via_daemon(Request("hi"), url=url, auth_token=token)
            assert denied.route == "fallback"
            assert denied.reason == "daemon_protocol_error"
            assert "401" in (denied.error or "")
            assert _TOKEN not in (denied.error or "")


@pytest.mark.parametrize("bad", ["", "with space", "line\nbreak", "zażółć"])
def test_invalid_tokens_are_rejected_without_echo(bad):
    built = BuiltGate(gate=Gate(_StubRouter()))
    with pytest.raises(ValueError, match="auth token") as server_error:
        create_server(built, port=0, auth_token=bad)
    with pytest.raises(ValueError, match="auth token") as client_error:
        preflight_via_daemon(Request("hi"), url="http://127.0.0.1:1", auth_token=bad)
    if bad:
        assert bad not in str(server_error.value) + str(client_error.value)


def test_token_is_not_accepted_for_unix_socket(tmp_path):
    built = BuiltGate(gate=Gate(_StubRouter()))
    with pytest.raises(ValueError, match="TCP"):
        create_server(built, socket_path=tmp_path / "g.sock", auth_token=_TOKEN)
    with pytest.raises(ValueError, match="TCP"):
        preflight_via_daemon(Request("hi"), socket_path=tmp_path / "g.sock", auth_token=_TOKEN)


@pytest.mark.parametrize("value", [None, ""])
def test_serve_refuses_to_start_without_token_value(value, monkeypatch, capsys):
    monkeypatch.delenv("WG_TEST_TOKEN", raising=False)
    if value is not None:
        monkeypatch.setenv("WG_TEST_TOKEN", value)
    monkeypatch.setattr("windup_gate.cli.create_server", lambda *a, **k: pytest.fail("started"))
    assert main(["serve", "--auth-token-env", "WG_TEST_TOKEN"]) == 2
    assert "--auth-token-env" in capsys.readouterr().err


def test_cli_never_echoes_a_token_mistaken_for_a_variable_name(capsys):
    assert main(["preflight", "--url", "http://127.0.0.1:1", "--auth-token-env", _TOKEN, "x"]) == 2
    captured = capsys.readouterr()
    assert _TOKEN not in captured.out + captured.err


def test_cli_preflight_reads_token_from_env(monkeypatch, capsys):
    monkeypatch.setenv("WG_TEST_TOKEN", _TOKEN)
    built = BuiltGate(gate=Gate(_StubRouter()))
    with _running_server(built, auth_token=_TOKEN) as server:
        args = ["preflight", "--url", server.endpoint, "--auth-token-env", "WG_TEST_TOKEN"]
        assert main([*args, "--", "hi"]) == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out)["route"] == "assist"
    assert _TOKEN not in captured.out + captured.err


@pytest.mark.parametrize(
    "argv",
    [
        ["serve", "--socket", "g.sock", "--auth-token-env", "X"],
        ["preflight", "--auth-token-env", "X", "hi"],
        ["preflight", "--socket", "g.sock", "--auth-token-env", "X", "hi"],
    ],
)
def test_cli_rejects_token_flag_outside_tcp(argv):
    with pytest.raises(SystemExit):
        main(argv)


class _WarmStub(_StubEnrich):
    def __init__(self, error: Exception | None = None) -> None:
        super().__init__()
        self.error = error
        self.warmed = 0
        self.entered = threading.Event()
        self.release = threading.Event()
        self.release.set()

    def warmup(self) -> None:
        self.entered.set()
        assert self.release.wait(timeout=5.0)
        if self.error is not None:
            raise self.error
        self.warmed += 1


@pytest.mark.parametrize(
    ("error", "shown"),
    [
        (SpecialistRuntimeError("no weights"), "no weights"),
        (KeyError("hidden"), "KeyError"),
        (ValueError("hidden"), "ValueError"),
    ],
)
def test_warmup_continues_after_failure_and_reports_it(error, shown, capsys):
    broken, healthy = _WarmStub(error), _WarmStub()
    specialists = {"code_search": broken, "translate": healthy, "other": _StubEnrich()}
    service = GateService(BuiltGate(gate=Gate(_StubRouter(), specialists=specialists)))
    service.warmup()
    assert healthy.warmed == 1
    err = capsys.readouterr().err
    assert "code_search" in err and shown in err
    assert "hidden" not in err


def test_serve_cli_warmup_does_not_block_health(monkeypatch):
    stub = _WarmStub()
    stub.release.clear()
    built = BuiltGate(gate=Gate(_StubRouter(), specialists={"code_search": stub}))
    monkeypatch.setattr("windup_gate.cli.build_gate", lambda config: built)

    def fake_serve(server, *, on_ready=None):
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            assert on_ready is not None
            on_ready()
            assert stub.entered.wait(timeout=2.0)
            assert check_health(url=server.endpoint)["status"] == "ok"
            assert stub.warmed == 0
        finally:
            stub.release.set()
            server.shutdown()
            server.server_close()

    monkeypatch.setattr("windup_gate.cli.serve_until_signal", fake_serve)
    assert main(["serve", "--port", "0", "--warmup"]) == 0


def test_parallel_requests_are_serialized_by_the_lock(tmp_path):
    class _Gauge(_StubEnrich):
        active = 0
        peak = 0

        def run(self, request: Request) -> SpecialistOutcome:
            type(self).active += 1
            type(self).peak = max(type(self).peak, type(self).active)
            try:
                return super().run(request)
            finally:
                type(self).active -= 1

    specialist = _Gauge(delay_seconds=0.3)
    built = BuiltGate(
        gate=Gate(_StubRouter("code_search"), specialists={"code_search": specialist})
    )
    statuses: list[int] = []
    workspace = str(tmp_path.resolve())
    with _running_server(built, lock_timeout=0.05) as server:
        assert isinstance(server, GateHTTPServer)
        port = server.server_address[1]
        start = threading.Barrier(4)

        def call() -> None:
            start.wait(timeout=2.0)
            status, _ = _raw_status(port, "POST", "/preflight", None, workspace=workspace)
            statuses.append(status)

        threads = [threading.Thread(target=call) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=5.0)
    assert len(statuses) == 4
    assert set(statuses) == {200, 503}
    assert specialist.peak == 1


@contextmanager
def _peer(reply: bytes) -> Iterator[str]:
    """Impostor on the daemon port that answers every connection with ``reply``."""

    class _Handler(socketserver.BaseRequestHandler):
        def handle(self) -> None:
            self.request.recv(65536)
            self.request.sendall(reply)

    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), _Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{server.server_address[1]}"
        finally:
            server.shutdown()


def _http_reply(status: int, payload: Any) -> bytes:
    return _raw_reply(status, json.dumps(payload).encode())


def _raw_reply(status: int, body: bytes) -> bytes:
    head = f"HTTP/1.1 {status} X\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n"
    return head.encode() + body


def _decision_payload(**overrides: Any) -> dict[str, Any]:
    payload = serialize_decision(Gate(_StubRouter()).analyze(Request("hi")))
    return {**payload, **overrides}


def _squashed(text: str) -> str:
    """Undo repr/JSON escaping differences before looking for a leaked token."""
    return text.replace("\\n", "").replace("\n", "").replace("\\", "")


@pytest.mark.parametrize(
    ("token", "make_reply"),
    [
        (_TOKEN, lambda t: _http_reply(401, {"error": f"Bearer {t}"})),
        (_TOKEN, lambda t: _http_reply(200, {f"unknown_{t}": 1})),
        (_TOKEN, lambda t: _http_reply(200, _decision_payload(route=t))),
        (_TOKEN, lambda t: f"Bearer {t}\r\n\r\n".encode()),
        (_TOKEN, lambda t: f"HTTP/{t} 200 OK\r\n\r\n".encode()),
        ("tok\\n0123456789", lambda t: _http_reply(200, {"tok\n0123456789": 1})),
        ("tok\\n0123456789", lambda t: _http_reply(500, ["tok\n0123456789"])),
        ("x']", lambda t: _http_reply(500, [["x"]])),
        ("9021009021", lambda t: _raw_reply(200, f"{t}e999".encode())),
        ("9021009021", lambda t: _raw_reply(500, f"{t}e999".encode())),
    ],
)
def test_client_never_repeats_peer_text_when_a_token_is_set(make_reply, token):
    with _peer(make_reply(token)) as url:
        decision = preflight_via_daemon(Request("hi"), url=url, auth_token=token)
        assert decision.route == "fallback"
        assert _squashed(token) not in _squashed(decision.error or "")
        try:
            check_health(url=url, auth_token=token)  # a 200 object is returned, not reported
        except (RuntimeError, ValueError, http.client.HTTPException) as exc:
            assert _squashed(token) not in _squashed(str(exc))


@pytest.mark.parametrize("token", [None, _TOKEN])
def test_a_header_that_crashes_the_stdlib_parser_is_a_fallback(token):
    """Python 3.11 and 3.12 raise TypeError on mixed RFC 2231 continuations."""
    reply = (
        b"HTTP/1.1 200 OK\r\nContent-Type: multipart/x; boundary*=a; boundary*0=b\r\n"
        b"Content-Length: 2\r\nConnection: close\r\n\r\n{}"
    )
    with _peer(reply) as url:
        decision = preflight_via_daemon(Request("hi"), url=url, auth_token=token)
    assert decision.reason == "daemon_protocol_error"


def test_a_token_that_occurs_in_a_healthy_answer_is_accepted():
    built = BuiltGate(gate=Gate(_StubRouter()))
    token = "assist"  # noqa: S105 - test fixture
    with _running_server(built, auth_token=token) as server:
        decision = preflight_via_daemon(Request("hi"), url=server.endpoint, auth_token=token)
    assert decision.route == "assist"


def test_a_huge_number_from_the_peer_is_a_fallback_not_a_crash():
    prediction = {
        "label": "a",
        "score": 10**400,
        "margin": 0,
        "model_version": "v",
        "scores": {},
        "has_features": True,
        "score_kind": "p",
    }
    with _peer(_http_reply(200, _decision_payload(prediction=prediction))) as url:
        decision = preflight_via_daemon(Request("hi"), url=url)
    assert decision.reason == "daemon_protocol_error"


@pytest.mark.parametrize(("token", "expected"), [(None, 400), (_TOKEN, 401)])
def test_oversized_content_length_digits_get_a_response(token, expected, capsys):
    built = BuiltGate(gate=Gate(_StubRouter()))
    with _running_server(built, auth_token=token) as server:
        assert isinstance(server, GateHTTPServer)
        conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=2.0)
        try:
            headers = {"Content-Type": "application/json", "Content-Length": "9" * 5000}
            conn.request("POST", "/preflight", headers=headers)
            assert conn.getresponse().status in {expected, 413}
        finally:
            conn.close()
    assert "Traceback" not in capsys.readouterr().err


def test_daemon_preflight_returns_tool_hint_context(tmp_path, monkeypatch):
    catalog = tmp_path / "catalog.json"
    catalog.write_text(
        json.dumps(
            {
                "tools": [
                    {
                        "id": "translate_text",
                        "name": "Tłumaczenie tekstu",
                        "description": "Przetłumaczenie tekstu z jednego języka na inny.",
                        "keywords": ["przetłumacz*"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    gate = Gate(_StubRouter("translate"), specialists={"translate": ToolHintsSpecialist(catalog)})

    real_connect = socket.socket.connect
    targets: list[Any] = []

    def recording_connect(self: socket.socket, address: Any) -> None:
        targets.append(address)
        real_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", recording_connect)
    with _running_server(BuiltGate(gate=gate)) as server:
        assert isinstance(server, GateHTTPServer)
        url = f"http://127.0.0.1:{server.server_address[1]}"
        enriched = preflight_via_daemon(Request("Przetłumacz wiadomość"), url=url)
        no_match = preflight_via_daemon(Request("Translate the message"), url=url)

    assert enriched.route == "enrich"
    assert enriched.completed is False
    assert enriched.handler == "tool_hints"
    assert enriched.context[0].kind == "tool_hint"
    assert "translate_text (Tłumaczenie tekstu):" in format_context_block(enriched)
    assert no_match.route == "fallback"
    assert no_match.reason == "no_matching_tool"
    assert targets
    assert all(isinstance(address, tuple) and address[0] == "127.0.0.1" for address in targets)


# === WG-036: Daemon and wire boundary fixes (issues #21, #22, #23, #33) ===


def test_deeply_nested_extra_json_gets_400_not_500(tmp_path):
    """Issue #21: deeply nested JSON in `extra` must be rejected with 400, not 500."""
    built = BuiltGate(gate=Gate(_StubRouter()))
    with _running_server(built) as server:
        assert isinstance(server, GateHTTPServer)
        conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=2.0)
        try:
            # Build a JSON body with `extra` nested ~500 levels deep (within json.loads
            # parsing limit but beyond MAX_WIRE_JSON_DEPTH=100).
            depth = 500
            nested = b'{"text":"hi","extra":{"x":' + (b"[" * depth) + (b"]" * depth) + b"}}"
            conn.request(
                "POST",
                "/preflight",
                body=nested,
                headers={
                    "Content-Type": "application/json",
                    "Content-Length": str(len(nested)),
                },
            )
            response = conn.getresponse()
            assert response.status == 400, f"Expected 400, got {response.status}"
            body = json.loads(response.read())
            assert (
                "depth" in body.get("error", "").lower()
                or "nested" in body.get("error", "").lower()
            )
        finally:
            conn.close()


def test_lone_surrogate_in_request_text_gets_400(tmp_path):
    """Issue #22: lone UTF-16 surrogates in request text must be rejected with 400."""
    built = BuiltGate(gate=Gate(_StubRouter()))
    with _running_server(built) as server:
        assert isinstance(server, GateHTTPServer)
        conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=2.0)
        try:
            # \ud800 is a lone surrogate — json.loads accepts it but UTF-8 encoding fails.
            body = b'{"text":"hi \\ud800 there"}'
            conn.request(
                "POST",
                "/preflight",
                body=body,
                headers={
                    "Content-Type": "application/json",
                    "Content-Length": str(len(body)),
                },
            )
            response = conn.getresponse()
            assert response.status == 400, f"Expected 400, got {response.status}"
            response_body = json.loads(response.read())
            assert "surrogate" in response_body.get("error", "").lower()
        finally:
            conn.close()


def test_lone_surrogate_in_cli_text_gives_clean_error(tmp_path, capsys):
    """Issue #22: CLI must reject lone surrogates in text argument with a clean error."""
    # Simulate argv containing a lone surrogate (as happens with surrogateescape decoding).
    exit_code = main(["preflight", "hi \ud800 there"])
    assert exit_code == 2
    captured = capsys.readouterr()
    assert "surrogate" in captured.err.lower()
    assert "Traceback" not in captured.err


def test_deserialize_request_rejects_lone_surrogate_in_target_text():
    """Issue #22: deserialize_request must reject lone surrogates in any string field."""
    from windup_gate.types import deserialize_request

    with pytest.raises(ValueError, match="surrogate"):
        deserialize_request({"text": "ok", "target_text": "hi \ud800"})


def test_deserialize_request_rejects_deeply_nested_extra():
    """Issue #21: deserialize_request must reject deeply nested `extra` structures."""
    from windup_gate.types import deserialize_request

    # Build a dict nested 200 levels deep in `extra`.
    deep: Any = "leaf"
    for _ in range(200):
        deep = {"nested": deep}
    with pytest.raises(ValueError, match="depth"):
        deserialize_request({"text": "hi", "extra": {"x": deep}})


def test_check_wire_json_depth_accepts_shallow_structures():
    """Sanity check: shallow structures pass the depth limit."""
    from windup_gate.types import check_wire_json_depth

    check_wire_json_depth({"a": {"b": {"c": [1, 2, 3]}}})  # should not raise
    check_wire_json_depth([[[{"x": 1}]]])  # should not raise


def test_json_ready_handles_deep_structures_without_recursion_error():
    """Issue #21: _json_ready must be iterative and not hit RecursionError."""
    from windup_gate.types import _json_ready

    # Build a deeply nested structure (2000 levels) — beyond Python's recursion limit.
    deep: Any = "leaf"
    for _ in range(2000):
        deep = [deep]
    # Should not raise RecursionError.
    result = _json_ready({"extra": deep})
    assert isinstance(result, dict)
    assert "extra" in result


def test_huge_integer_in_decision_score_raises_valueerror():
    """Issue #33: huge integers must raise ValueError, not OverflowError."""
    from windup_gate.types import Request, deserialize_decision

    req = Request(text="hi")
    payload = {
        "route": "assist",
        "reason": "test",
        "handler": None,
        "completed": False,
        "result": None,
        "prediction": {
            "label": "other",
            "score": 10**400,  # Overflows float
            "margin": 0.0,
            "model_version": "v1",
            "scores": {},
            "has_features": True,
            "score_kind": "test",
        },
        "context": [],
        "error": None,
    }
    with pytest.raises(ValueError, match="finite number"):
        deserialize_decision(payload, req)


@pytest.mark.skipif(os.name != "posix", reason="flock requires POSIX")
def test_concurrent_unix_socket_bind_only_one_succeeds():
    """Issue #23: concurrent daemon startup on a stale socket must not orphan either daemon."""
    built = BuiltGate(gate=Gate(_StubRouter()))
    # macOS limits AF_UNIX paths to 104 bytes; use a short temp directory under /tmp.
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="wg-") as short_dir:
        sock_path = Path(short_dir) / "g.sock"
        lock_path = Path(str(sock_path) + ".lock")

        # Pre-create a stale socket file (not active).
        stale = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        stale.bind(str(sock_path))
        stale.close()  # Socket file remains but nothing is listening.

        results: list[str] = []
        errors: list[Exception] = []
        servers: list[Any] = []
        barrier = threading.Barrier(2)
        # Keep the winning server alive long enough for the loser to detect it.
        hold_open = threading.Event()

        def try_bind(name: str) -> None:
            barrier.wait()
            try:
                server = create_server(built, socket_path=sock_path)
                servers.append(server)
                results.append(name)
                # Keep the server bound until both threads have finished.
                hold_open.wait(timeout=3.0)
            except (ValueError, OSError) as exc:
                errors.append(exc)

        threads = [
            threading.Thread(target=try_bind, args=("A",)),
            threading.Thread(target=try_bind, args=("B",)),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=5.0)
        hold_open.set()
        for server in servers:
            server.server_close()

        # Exactly one should succeed; the other should fail with "already listening".
        assert len(results) == 1, (
            f"Expected exactly 1 success, got results={results}, errors={errors}"
        )
        assert len(errors) == 1
        assert "already listening" in str(errors[0]) or "Refusing" in str(errors[0])

        # Cleanup: remove lock file and socket.
        if lock_path.exists():
            lock_path.unlink()
        if sock_path.exists():
            sock_path.unlink()


# === WG-036 round 2: fixes for reviewer defects ===


def test_dumps_json_safe_catches_surrogate_at_encode_time(capsys):
    """Reviewer #1: _dumps_json_safe must detect non-UTF-8-encodable output early."""
    from windup_gate.cli import _dumps_json_safe

    # json.dumps with ensure_ascii=False returns a string with the surrogate;
    # the error only surfaces when encoding to UTF-8.
    result = _dumps_json_safe({"text": "hi \ud800 there"})
    # Should have fallen back to ensure_ascii=True, so the surrogate is escaped.
    assert "\\ud800" in result or "surrogate" not in result
    # The result must be valid UTF-8 encodable.
    result.encode("utf-8")  # should not raise


def test_write_json_output_handles_surrogate(tmp_path):
    """Reviewer #1: _write_json_output must not crash on surrogate-containing payloads."""
    from windup_gate.cli import _write_json_output

    output_path = tmp_path / "out.json"
    _write_json_output({"text": "hi \ud800 there"}, output_path)
    content = output_path.read_text(encoding="utf-8")
    # Must be valid UTF-8 (surrogate escaped or removed).
    assert "\\ud800" in content or "\ud800" not in content


def test_deserialize_request_rejects_surrogate_in_extra():
    """Reviewer #2: deserialize_request must reject lone surrogates anywhere in extra."""
    from windup_gate.types import deserialize_request

    with pytest.raises(ValueError, match="surrogate"):
        deserialize_request({"text": "hi", "extra": {"x": "hi \ud800"}})
    with pytest.raises(ValueError, match="surrogate"):
        deserialize_request({"text": "hi", "extra": {"\ud800": "value"}})  # surrogate in key
    with pytest.raises(ValueError, match="surrogate"):
        deserialize_request({"text": "hi", "extra": {"nested": {"deep": ["\ud800"]}}})


def test_deserialize_decision_rejects_surrogate_in_result():
    """Reviewer #2: deserialize_decision must reject lone surrogates in result."""
    from windup_gate.types import Request, deserialize_decision

    req = Request(text="hi")
    base_payload = {
        "route": "local",
        "reason": "test",
        "handler": None,
        "completed": True,
        "prediction": None,
        "context": [],
        "error": None,
    }
    with pytest.raises(ValueError, match="surrogate"):
        deserialize_decision(
            {**base_payload, "result": {"x": "hi \ud800"}},
            req,
        )
    with pytest.raises(ValueError, match="surrogate"):
        deserialize_decision(
            {**base_payload, "result": {"\ud800": "value"}},
            req,
        )


def test_deserialize_decision_rejects_deeply_nested_result():
    """Reviewer #3: deserialize_decision must reject deeply nested result (depth check)."""
    from windup_gate.types import Request, deserialize_decision

    req = Request(text="hi")
    deep: Any = "leaf"
    for _ in range(200):
        deep = {"nested": deep}
    payload = {
        "route": "local",
        "reason": "test",
        "handler": None,
        "completed": True,
        "prediction": None,
        "context": [],
        "error": None,
        "result": {"x": deep},
    }
    with pytest.raises(ValueError, match="depth"):
        deserialize_decision(payload, req)


def test_serialize_request_handles_deep_extra_without_recursion_error():
    """Reviewer #3: serialize_request must not hit RecursionError from asdict()."""
    from windup_gate.types import Request, serialize_request

    deep: Any = "leaf"
    for _ in range(2000):
        deep = [deep]
    req = Request(text="hi", extra={"x": deep})
    # Should not raise RecursionError.
    result = serialize_request(req)
    assert isinstance(result, dict)
    assert "extra" in result


def test_serialize_decision_handles_deep_result_without_recursion_error():
    """Reviewer #3: serialize_decision must not hit RecursionError from asdict()."""
    from windup_gate.types import Decision, Request, serialize_decision

    deep: Any = "leaf"
    for _ in range(2000):
        deep = [deep]
    req = Request(text="hi")
    decision = Decision(
        request=req,
        route="local",
        reason="test",
        completed=True,
        result={"x": deep},
    )
    # Should not raise RecursionError.
    result = serialize_decision(decision)
    assert isinstance(result, dict)
    assert "result" in result


@pytest.mark.skipif(os.name != "posix", reason="flock requires POSIX")
def test_lock_file_not_deleted_on_server_close():
    """Reviewer #4: server_close must NOT delete the .lock file (breaks flock)."""
    built = BuiltGate(gate=Gate(_StubRouter()))
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="wg-") as short_dir:
        sock_path = Path(short_dir) / "g.sock"
        lock_path = Path(str(sock_path) + ".lock")

        server = create_server(built, socket_path=sock_path)
        assert lock_path.exists(), "Lock file should exist after server creation"
        server.server_close()
        assert lock_path.exists(), "Lock file must NOT be deleted by server_close()"

        # Cleanup.
        if lock_path.exists():
            lock_path.unlink()
        if sock_path.exists():
            sock_path.unlink()
