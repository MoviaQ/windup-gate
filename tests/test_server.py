"""Integration and security tests for the local windup-gate daemon and client."""

import http.client
import json
import os
import stat
import tempfile
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from windup_gate.cli import main
from windup_gate.config import BuiltGate
from windup_gate.gate import Gate
from windup_gate.policy import Policy
from windup_gate.server import (
    GateHTTPServer,
    GateUnixServer,
    check_health,
    create_server,
    preflight_via_daemon,
    validate_loopback_host,
    validate_loopback_url,
)
from windup_gate.types import (
    ContextItem,
    Prediction,
    Request,
    SpecialistMode,
    SpecialistOutcome,
    deserialize_decision,
)


class _StubRouter:
    labels: tuple[str, ...] = ("code_search", "detect_language", "translate", "other")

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

    def __init__(self, *, delay_seconds: float = 0.0) -> None:
        self.delay_seconds = delay_seconds
        self.calls = 0

    def can_handle(self, request: Request) -> str | None:
        return None if request.workspace else "missing_workspace"

    def run(self, request: Request) -> SpecialistOutcome:
        self.calls += 1
        if self.delay_seconds > 0:
            time.sleep(self.delay_seconds)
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
) -> Iterator[GateHTTPServer | GateUnixServer]:
    server = create_server(
        built,
        host=host,
        port=port,
        socket_path=socket_path,
        request_timeout=request_timeout,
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


def test_loopback_tcp_health_preflight_and_error_codes(tmp_path):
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
        url = f"http://127.0.0.1:{port}"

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
        assert specialist.calls == 1

        # Verify HTTP error handling (404, 400 invalid JSON/schema, 413 oversized).
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2.0)
        try:
            conn.request("GET", "/unknown")
            assert conn.getresponse().status == 404

            conn.request("POST", "/unknown", body=b"{}", headers={"Content-Length": "2"})
            assert conn.getresponse().status == 404

            conn.request("POST", "/preflight", body=b"not-json", headers={"Content-Length": "8"})
            assert conn.getresponse().status == 400

            bad_schema = json.dumps({"text": "ok", "unexpected": 1}).encode("utf-8")
            conn.request(
                "POST",
                "/preflight",
                body=bad_schema,
                headers={"Content-Length": str(len(bad_schema))},
            )
            assert conn.getresponse().status == 400

            conn.request("POST", "/preflight", headers={"Content-Length": str(10_000_000)})
            assert conn.getresponse().status == 413
        finally:
            conn.close()


def test_unix_socket_permissions_cleanup_and_cli_round_trip(tmp_path, capsys):
    workspace = tmp_path / "repo"
    workspace.mkdir()
    built = BuiltGate(
        gate=Gate(_StubRouter("code_search"), specialists={"code_search": _StubEnrich()})
    )

    # macOS limits AF_UNIX paths to 104 bytes; use a short temp directory under /tmp.
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="wg-") as short_dir:
        sock_path = Path(short_dir) / "gate.sock"
        with _running_server(built, socket_path=sock_path) as server:
            assert isinstance(server, GateUnixServer)
            mode = stat.S_IMODE(os.lstat(sock_path).st_mode)
            assert mode == 0o600
            assert check_health(socket_path=sock_path)["status"] == "ok"

            exit_code = main(
                [
                    "preflight",
                    "Find run()",
                    "--workspace",
                    str(workspace),
                    "--socket",
                    str(sock_path),
                    "--include-context-block",
                ]
            )
            assert exit_code == 0
            payload = json.loads(capsys.readouterr().out)
            assert payload["route"] == "enrich"
            assert payload["completed"] is False
            assert "src/main.py:1-3" in payload["context_block"]

        assert not sock_path.exists()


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
        assert decision.completed is False
        assert decision.error is not None

    # Missing daemon via CLI never blocks the user (exit code 0, explicit fallback JSON + stderr).
    missing_sock = tmp_path / "missing.sock"
    assert main(["preflight", "Przetłumacz wiadomość", "--socket", str(missing_sock)]) == 0
    captured = capsys.readouterr()
    fallback = json.loads(captured.out)
    assert fallback["route"] == "fallback"
    assert fallback["reason"] == "daemon_unavailable"
    assert fallback["completed"] is False
    assert fallback["request"]["text"] == "Przetłumacz wiadomość"
    assert "daemon" in captured.err.lower()


@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.1.1", "example.com", "::"])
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
        {"route": "fallback", "reason": "", "completed": False},
        {
            "route": "fallback",
            "reason": "x",
            "prediction": {
                "label": "a",
                "score": True,
                "margin": 0.1,
                "model_version": "v",
                "scores": {"a": 0.5},
            },
        },
        {"route": "enrich", "reason": "x", "context": [{"kind": "bad", "source": "s"}]},
    ],
)
def test_deserialize_decision_enforces_invariants(payload: dict[str, Any]):
    with pytest.raises(ValueError):
        deserialize_decision(payload, Request("hello"))


def test_cli_daemon_client_path_does_not_import_sklearn():
    import subprocess
    import sys

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, windup_gate.cli, windup_gate.server; "
            "assert 'sklearn' not in sys.modules and 'torch' not in sys.modules",
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
