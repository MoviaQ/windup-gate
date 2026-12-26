import io
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from windup_gate.config import BuiltGate, load_config
from windup_gate.gate import Gate
from windup_gate.mcp_server import (
    DEFAULT_PROTOCOL_VERSION,
    MCPServer,
    build_mcp_server,
)
from windup_gate.policy import Policy
from windup_gate.types import ContextItem, Prediction, Request, SpecialistMode, SpecialistOutcome


class _StubRouter:
    labels: tuple[str, ...] = ("code_help", "detect_language", "other", "summarize", "translate")
    model_version = "stub-router-v1"

    def __init__(self, label: str = "code_help", score: float = 0.9, margin: float = 0.7) -> None:
        self._label = label
        self._score = score
        self._margin = margin

    def predict(self, text: str) -> Prediction:
        del text
        return Prediction(
            label=self._label,
            score=self._score,
            margin=self._margin,
            model_version=self.model_version,
            scores={self._label: self._score, "other": max(0.0, self._score - self._margin)},
        )


class _StubSolveSpecialist:
    name = "detect_language"
    mode: SpecialistMode = "solve"

    def __init__(self, *, accepted: bool = True, fail: bool = False) -> None:
        self._accepted = accepted
        self._fail = fail

    def can_handle(self, request: Request) -> str | None:
        if not (request.target_text and request.target_text.strip()):
            return "missing_target_text"
        return None

    def run(self, request: Request) -> SpecialistOutcome:
        if self._fail:
            raise RuntimeError("boom secret-token-123")
        if not self._accepted:
            return SpecialistOutcome(
                specialist=self.name,
                mode="solve",
                accepted=False,
                reason="uncertain_language",
                model_version="stub-lang-v1",
                latency_ms=1.2,
            )
        return SpecialistOutcome(
            specialist=self.name,
            mode="solve",
            accepted=True,
            reason="detected_language",
            model_version="stub-lang-v1",
            payload={"language": "pl", "target_preview": request.target_text},
            latency_ms=1.5,
        )


class _StubEnrichSpecialist:
    name = "search_code"
    mode: SpecialistMode = "enrich"

    def __init__(
        self,
        *,
        content: str = "def hello():\n    return 42",
        accepted: bool = True,
        items_count: int = 1,
    ) -> None:
        self._content = content
        self._accepted = accepted
        self._items_count = items_count

    def can_handle(self, request: Request) -> str | None:
        if request.workspace is None:
            return "workspace_required"
        return None

    def run(self, request: Request) -> SpecialistOutcome:
        del request
        if not self._accepted:
            return SpecialistOutcome(
                specialist=self.name,
                mode="enrich",
                accepted=False,
                reason="no_code_match",
                model_version="stub-search-v1",
                latency_ms=0.8,
            )
        items = tuple(
            ContextItem(
                kind="file_slice",
                source=self.name,
                path=f"src/mod_{idx}.py",
                start_line=1,
                end_line=2,
                content=self._content,
                score=2.0,
            )
            for idx in range(self._items_count)
        )
        return SpecialistOutcome(
            specialist=self.name,
            mode="enrich",
            accepted=True,
            reason="matched_code",
            model_version="stub-search-v1",
            context=items,
            latency_ms=2.3,
        )


def _rpc(server: MCPServer, payload: dict[str, Any]) -> dict[str, Any] | None:
    raw = json.dumps(payload, ensure_ascii=False)
    reply = server.handle_line(raw)
    if reply is None:
        return None
    parsed = json.loads(reply)
    assert isinstance(parsed, dict)
    return parsed


def _tool_payload(response: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    result = response["result"]
    is_error = bool(result.get("isError", False))
    content = result["content"]
    assert isinstance(content, list) and len(content) == 1
    assert content[0]["type"] == "text"
    return json.loads(content[0]["text"]), is_error


def test_initialize_ping_and_notification_lifecycle(tmp_path: Path) -> None:
    server = build_mcp_server(default_workspace=tmp_path)

    init_resp = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "test-client", "version": "1.0"},
            },
        },
    )
    assert init_resp is not None
    assert init_resp["id"] == 1
    assert init_resp["result"]["protocolVersion"] == "2025-03-26"
    assert init_resp["result"]["serverInfo"]["name"] == "windup-gate"
    assert "tools" in init_resp["result"]["capabilities"]

    assert _rpc(server, {"jsonrpc": "2.0", "method": "notifications/initialized"}) is None

    ping_resp = _rpc(server, {"jsonrpc": "2.0", "id": "p-1", "method": "ping"})
    assert ping_resp == {"jsonrpc": "2.0", "id": "p-1", "result": {}}

    unsupported_init = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "initialize",
            "params": {"protocolVersion": "1999-01-01"},
        },
    )
    assert unsupported_init is not None
    assert unsupported_init["result"]["protocolVersion"] == DEFAULT_PROTOCOL_VERSION


def test_zero_config_exposes_coding_tools_with_read_only_annotations(tmp_path: Path) -> None:
    server = build_mcp_server(default_workspace=tmp_path)
    resp = _rpc(server, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert resp is not None
    tools = resp["result"]["tools"]
    names = {tool["name"] for tool in tools}
    assert names == {
        "gate_preflight",
        "repo_context",
        "search_code",
        "select_tests",
        "localize_error",
    }
    for tool in tools:
        assert tool["annotations"]["readOnlyHint"] is True
        assert tool["annotations"]["destructiveHint"] is False
        assert tool["annotations"]["openWorldHint"] is False
        assert tool["inputSchema"]["type"] == "object"
        assert tool["inputSchema"]["additionalProperties"] is False


def test_config_exposes_only_configured_offline_specialists_unless_coding_tools_enabled(
    tmp_path: Path,
) -> None:
    cfg_path = tmp_path / "gate.toml"
    cfg_path.write_text(
        "[router]\n"
        'kind = "rules"\n'
        "\n"
        "[specialists.code_help]\n"
        "enabled = true\n"
        'kind = "search_code"\n'
        "\n"
        "[specialists.summarize]\n"
        "enabled = true\n"
        'kind = "ollama_helper"\n',
        encoding="utf-8",
    )
    config = load_config(cfg_path)
    stderr_buf = io.StringIO()
    server = build_mcp_server(config=config, default_workspace=tmp_path, err_stream=stderr_buf)
    resp = _rpc(server, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert resp is not None
    names = {tool["name"] for tool in resp["result"]["tools"]}
    assert names == {"gate_preflight", "search_code"}
    assert "ollama_helper" in stderr_buf.getvalue()

    server_with_coding = build_mcp_server(
        config=config,
        default_workspace=tmp_path,
        include_coding_tools=True,
        err_stream=io.StringIO(),
    )
    resp2 = _rpc(server_with_coding, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert resp2 is not None
    names2 = {tool["name"] for tool in resp2["result"]["tools"]}
    assert names2 == {
        "gate_preflight",
        "repo_context",
        "search_code",
        "select_tests",
        "localize_error",
    }


def test_tools_call_coding_specialists_end_to_end(tmp_path: Path) -> None:
    src = tmp_path / "src"
    tests_dir = tmp_path / "tests"
    src.mkdir()
    tests_dir.mkdir()
    app_file = src / "billing.py"
    app_file.write_text(
        "def compute_invoice(amount: int) -> int:\n"
        "    if amount < 0:\n"
        "        raise ValueError('negative amount')\n"
        "    return amount * 2\n",
        encoding="utf-8",
    )
    (tests_dir / "test_billing.py").write_text(
        "from billing import compute_invoice\n\n"
        "def test_ok():\n"
        "    assert compute_invoice(2) == 4\n",
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text(
        "OPENAI_API_KEY=sk-secret12345678901234567890\n", encoding="utf-8"
    )

    server = build_mcp_server(default_workspace=tmp_path)

    search_resp = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {"name": "search_code", "arguments": {"query": "compute_invoice"}},
        },
    )
    assert search_resp is not None
    data, is_error = _tool_payload(search_resp)
    assert is_error is False
    assert data["completed"] is False
    assert data["mode"] == "enrich"
    assert data["accepted"] is True
    assert any(item["path"] == "src/billing.py" for item in data["context"])

    tests_resp = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 11,
            "method": "tools/call",
            "params": {
                "name": "select_tests",
                "arguments": {"changed_files": ["src/billing.py"]},
            },
        },
    )
    assert tests_resp is not None
    data, is_error = _tool_payload(tests_resp)
    assert is_error is False
    assert data["completed"] is False
    assert any(item["path"] == "tests/test_billing.py" for item in data["context"])

    tb = (
        "Traceback (most recent call last):\n"
        f'  File "{app_file}", line 3, in compute_invoice\n'
        "    raise ValueError('negative amount')\n"
        "ValueError: negative amount\n"
    )
    err_resp = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 12,
            "method": "tools/call",
            "params": {"name": "localize_error", "arguments": {"traceback": tb}},
        },
    )
    assert err_resp is not None
    data, is_error = _tool_payload(err_resp)
    assert is_error is False
    assert data["completed"] is False
    assert data["accepted"] is True
    assert data["context"][0]["path"] == "src/billing.py"

    repo_resp = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 13,
            "method": "tools/call",
            "params": {"name": "repo_context", "arguments": {}},
        },
    )
    assert repo_resp is not None
    data, is_error = _tool_payload(repo_resp)
    assert is_error is False
    assert data["completed"] is False
    assert not any(".env" in (item["path"] or "") for item in data["context"])


def test_policy_budget_redaction_and_invariants_are_enforced(tmp_path: Path) -> None:
    secret_enrich = _StubEnrichSpecialist(
        content="token = 'ghp_abcdefghijklmnopqrstuvwxyz1234567890'",
        items_count=1,
    )
    solve = _StubSolveSpecialist(accepted=True)
    built = BuiltGate(
        gate=Gate(
            _StubRouter("code_help"),
            Policy(max_context_chars=200, max_context_items=2, max_chars=50),
            specialists={"code_help": secret_enrich, "detect_language": solve},
        )
    )
    server = MCPServer(built, default_workspace=tmp_path)

    resp = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "search_code", "arguments": {"query": "token"}},
        },
    )
    assert resp is not None
    data, is_error = _tool_payload(resp)
    assert is_error is False
    assert data["completed"] is False
    assert "ghp_abcdefghijklmnopqrstuvwxyz1234567890" not in json.dumps(data)
    assert "[REDACTED_SECRET]" in data["context"][0]["content"]

    long_prompt = "x" * 60
    preflight_resp = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "gate_preflight", "arguments": {"text": long_prompt}},
        },
    )
    assert preflight_resp is not None
    pf_data, pf_error = _tool_payload(preflight_resp)
    assert pf_error is False
    assert pf_data["route"] == "fallback"
    assert pf_data["reason"] == "input_too_long"
    assert pf_data["completed"] is False
    assert pf_data["request"]["text"] == long_prompt

    solve_resp = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "detect_language", "arguments": {"target_text": "Cześć świecie"}},
        },
    )
    assert solve_resp is not None
    solve_data, solve_error = _tool_payload(solve_resp)
    assert solve_error is False
    assert solve_data["completed"] is True
    assert solve_data["result"]["language"] == "pl"

    huge_enrich = _StubEnrichSpecialist(content="a" * 300, items_count=1)
    tight_server = MCPServer(
        BuiltGate(
            gate=Gate(
                _StubRouter("code_help"),
                Policy(max_context_chars=50, max_context_items=2),
                specialists={"code_help": huge_enrich},
            )
        ),
        default_workspace=tmp_path,
    )
    budget_resp = _rpc(
        tight_server,
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "search_code", "arguments": {"query": "anything"}},
        },
    )
    assert budget_resp is not None
    budget_data, budget_error = _tool_payload(budget_resp)
    assert budget_error is True
    assert budget_data["error"] == "context_budget_exceeded"


def test_errors_unknown_tool_bad_args_workspace_escape_and_runtime_failure(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    outside = tmp_path / "outside"
    allowed.mkdir()
    outside.mkdir()

    failing_solve = _StubSolveSpecialist(fail=True)
    server = MCPServer(
        BuiltGate(
            gate=Gate(
                _StubRouter("detect_language"),
                Policy(),
                specialists={"detect_language": failing_solve},
            )
        ),
        default_workspace=allowed,
        include_coding_tools=True,
    )

    unknown_tool = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "does_not_exist", "arguments": {}},
        },
    )
    assert unknown_tool is not None
    assert unknown_tool["error"]["code"] == -32602

    bad_args = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "search_code", "arguments": {"unknown_key": 1}},
        },
    )
    assert bad_args is not None
    err_data, is_error = _tool_payload(bad_args)
    assert is_error is True
    assert "unknown_key" in err_data["error"]

    escape_resp = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "repo_context", "arguments": {"workspace": str(outside)}},
        },
    )
    assert escape_resp is not None
    escape_data, escape_err = _tool_payload(escape_resp)
    assert escape_err is True
    assert "workspace" in escape_data["error"].lower()

    crash_resp = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "detect_language", "arguments": {"target_text": "hello"}},
        },
    )
    assert crash_resp is not None
    crash_data, crash_err = _tool_payload(crash_resp)
    assert crash_err is True
    assert "Traceback" not in json.dumps(crash_data)

    parse_err = server.handle_line("{not valid json")
    assert parse_err is not None
    assert json.loads(parse_err)["error"]["code"] == -32700

    unknown_method = _rpc(server, {"jsonrpc": "2.0", "id": 5, "method": "resources/list"})
    assert unknown_method is not None
    assert unknown_method["error"]["code"] == -32601


def test_stdio_subprocess_roundtrip_keeps_stdout_pure_jsonrpc(tmp_path: Path) -> None:
    (tmp_path / "hello.py").write_text("def greet():\n    return 'hi'\n", encoding="utf-8")
    messages = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26", "capabilities": {}},
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "search_code", "arguments": {"query": "greet"}},
        },
    ]
    stdin_payload = "\n".join(json.dumps(m) for m in messages) + "\n"
    proc = subprocess.run(
        [sys.executable, "-m", "windup_gate", "mcp", "--workspace", str(tmp_path)],
        input=stdin_payload,
        text=True,
        capture_output=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    assert len(lines) == 3
    parsed = [json.loads(line) for line in lines]
    assert [item["id"] for item in parsed] == [1, 2, 3]
    assert parsed[0]["result"]["serverInfo"]["name"] == "windup-gate"
    tool_names = {tool["name"] for tool in parsed[1]["result"]["tools"]}
    assert "search_code" in tool_names
    call_body = json.loads(parsed[2]["result"]["content"][0]["text"])
    assert call_body["accepted"] is True
    assert call_body["completed"] is False
    assert call_body["context"][0]["path"] == "hello.py"


def test_tool_hints_abstention_context_block_and_item_budget(tmp_path: Path) -> None:
    catalog_path = tmp_path / "catalog.json"
    catalog_path.write_text(
        json.dumps(
            {
                "tools": [
                    {
                        "id": "translate_tool",
                        "name": "Translator",
                        "description": "Translate text between languages.",
                        "keywords": ["translate", "english"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    cfg_path = tmp_path / "gate.toml"
    cfg_path.write_text(
        "[router]\n"
        'kind = "rules"\n'
        "\n"
        "[specialists.translate]\n"
        "enabled = true\n"
        'kind = "tool_hints"\n'
        f'catalog = "{catalog_path.name}"\n',
        encoding="utf-8",
    )
    server = build_mcp_server(config=load_config(cfg_path))

    hit_resp = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "tool_hints", "arguments": {"text": "please translate to english"}},
        },
    )
    assert hit_resp is not None
    hit_data, hit_err = _tool_payload(hit_resp)
    assert hit_err is False
    assert hit_data["accepted"] is True
    assert hit_data["completed"] is False
    assert hit_data["context"][0]["kind"] == "tool_hint"

    miss_resp = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "tool_hints", "arguments": {"text": "zzzz unrelated query"}},
        },
    )
    assert miss_resp is not None
    miss_data, miss_err = _tool_payload(miss_resp)
    assert miss_err is False
    assert miss_data["accepted"] is False
    assert miss_data["completed"] is False
    assert miss_data["reason"] == "no_matching_tool"
    assert miss_data["context"] == []

    secret_enrich = _StubEnrichSpecialist(
        content="secret = 'sk-1234567890abcdefghijklmnop'",
        items_count=1,
    )
    uncertain_solve = _StubSolveSpecialist(accepted=False)
    many_items_enrich = _StubEnrichSpecialist(content="ok", items_count=3)
    custom = MCPServer(
        BuiltGate(
            gate=Gate(
                _StubRouter("code_help"),
                Policy(max_context_items=2, max_chars=25),
                specialists={"code_help": secret_enrich, "detect_language": uncertain_solve},
            )
        ),
        default_workspace=tmp_path,
    )

    pf_resp = _rpc(
        custom,
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "gate_preflight",
                "arguments": {"text": "find secret", "include_context_block": True},
            },
        },
    )
    assert pf_resp is not None
    pf_data, pf_err = _tool_payload(pf_resp)
    assert pf_err is False
    assert pf_data["route"] == "enrich"
    assert pf_data["completed"] is False
    assert "sk-1234567890abcdefghijklmnop" not in json.dumps(pf_data)
    assert "[REDACTED_SECRET]" in pf_data["context_block"]

    abstain_solve = _rpc(
        custom,
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "detect_language", "arguments": {"target_text": "???"}},
        },
    )
    assert abstain_solve is not None
    abstain_data, abstain_err = _tool_payload(abstain_solve)
    assert abstain_err is False
    assert abstain_data["accepted"] is False
    assert abstain_data["completed"] is False
    assert abstain_data["result"] is None

    too_long = _rpc(
        custom,
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {"name": "search_code", "arguments": {"query": "a" * 30}},
        },
    )
    assert too_long is not None
    tl_data, tl_err = _tool_payload(too_long)
    assert tl_err is True
    assert tl_data["error"] == "input_too_long"

    many_server = MCPServer(
        BuiltGate(
            gate=Gate(
                _StubRouter("code_help"),
                Policy(max_context_items=2),
                specialists={"code_help": many_items_enrich},
            )
        ),
        default_workspace=tmp_path,
    )
    many_resp = _rpc(
        many_server,
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {"name": "search_code", "arguments": {"query": "hi"}},
        },
    )
    assert many_resp is not None
    many_data, many_err = _tool_payload(many_resp)
    assert many_err is True
    assert many_data["error"] == "context_too_many_items"


def test_workspace_symlink_escape_relative_rejection_and_jsonrpc_bounds(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    outside = tmp_path / "outside"
    allowed.mkdir()
    outside.mkdir()
    escape_link = allowed / "link_out"
    escape_link.symlink_to(outside, target_is_directory=True)

    confined = build_mcp_server(default_workspace=allowed)
    sym_resp = _rpc(
        confined,
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "repo_context", "arguments": {"workspace": str(escape_link)}},
        },
    )
    assert sym_resp is not None
    sym_data, sym_err = _tool_payload(sym_resp)
    assert sym_err is True
    assert "workspace" in sym_data["error"].lower()

    unconfined = build_mcp_server()
    missing_ws = _rpc(
        unconfined,
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "repo_context", "arguments": {}},
        },
    )
    assert missing_ws is not None
    mws_data, mws_err = _tool_payload(missing_ws)
    assert mws_err is True
    assert mws_data["error"] == "workspace_required"

    rel_ws = _rpc(
        unconfined,
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "repo_context", "arguments": {"workspace": "relative/path"}},
        },
    )
    assert rel_ws is not None
    rws_data, rws_err = _tool_payload(rel_ws)
    assert rws_err is True
    assert "absolute" in rws_data["error"].lower()

    nan_reply = confined.handle_line('{"jsonrpc":"2.0","id":4,"method":"ping","params":{"x":NaN}}')
    assert nan_reply is not None
    assert json.loads(nan_reply)["error"]["code"] == -32700

    deep_line = (
        '{"jsonrpc":"2.0","id":5,"method":"ping","params":{"a":' + "[" * 120 + "]" * 120 + "}}"
    )
    deep_reply = confined.handle_line(deep_line)
    assert deep_reply is not None
    assert json.loads(deep_reply)["error"]["code"] == -32700

    bool_id = _rpc(confined, {"jsonrpc": "2.0", "id": True, "method": "ping"})
    assert bool_id is not None
    assert bool_id["error"]["code"] == -32600

    in_buf = io.StringIO(
        "x" * (1024 * 1024 + 10)
        + "\n"
        + json.dumps({"jsonrpc": "2.0", "id": 9, "method": "ping"})
        + "\n"
    )
    out_buf = io.StringIO()
    confined.serve_stdio(in_stream=in_buf, out_stream=out_buf)
    out_lines = [json.loads(line) for line in out_buf.getvalue().splitlines() if line.strip()]
    assert len(out_lines) == 2
    assert out_lines[0]["error"]["code"] == -32700
    assert out_lines[1] == {"jsonrpc": "2.0", "id": 9, "result": {}}


def test_cli_mcp_error_exits_cleanly_without_stdout_and_supports_telemetry(tmp_path: Path) -> None:
    bad_ws = subprocess.run(
        [sys.executable, "-m", "windup_gate", "mcp", "--workspace", str(tmp_path / "missing")],
        input="",
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )
    assert bad_ws.returncode == 2
    assert bad_ws.stdout == ""
    assert "error:" in bad_ws.stderr

    log_path = tmp_path / "private" / "mcp-logs.jsonl"
    cfg_path = tmp_path / "gate.toml"
    cfg_path.write_text('[router]\nkind = "rules"\n', encoding="utf-8")
    req = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "gate_preflight", "arguments": {"text": "Przetłumacz to zdanie"}},
        }
    )
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "windup_gate",
            "mcp",
            "--config",
            str(cfg_path),
            "--telemetry-log",
            str(log_path),
        ],
        input=req + "\n",
        text=True,
        capture_output=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    reply = json.loads(proc.stdout.strip())
    pf = json.loads(reply["result"]["content"][0]["text"])
    assert pf["route"] == "assist"
    assert pf["completed"] is False
    assert log_path.is_file()
    entries = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    assert len(entries) == 1
    assert entries[0]["route"] == "assist"


def test_invalid_utf8_stdin_recovers_with_parse_error_in_subprocess(tmp_path: Path) -> None:
    ping1 = b'{"jsonrpc":"2.0","id":1,"method":"ping"}\n'
    bad_utf8 = b"\xff\xfe\n"
    ping2 = b'{"jsonrpc":"2.0","id":2,"method":"ping"}\n'
    proc = subprocess.run(
        [sys.executable, "-m", "windup_gate", "mcp", "--workspace", str(tmp_path)],
        input=ping1 + bad_utf8 + ping2,
        capture_output=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", errors="replace")
    replies = [json.loads(line) for line in proc.stdout.decode("utf-8").splitlines() if line]
    assert len(replies) == 3
    assert replies[0] == {"jsonrpc": "2.0", "id": 1, "result": {}}
    assert replies[1]["id"] is None
    assert replies[1]["error"]["code"] == -32700
    assert replies[2] == {"jsonrpc": "2.0", "id": 2, "result": {}}


def test_jsonrpc_batch_requests_and_edge_cases(tmp_path: Path) -> None:
    server = build_mcp_server(default_workspace=tmp_path)

    mixed_batch = server.handle_line(
        json.dumps(
            [
                {"jsonrpc": "2.0", "id": 1, "method": "ping"},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "ping"},
                123,
            ]
        )
    )
    assert mixed_batch is not None
    parsed = json.loads(mixed_batch)
    assert isinstance(parsed, list)
    assert len(parsed) == 3
    assert parsed[0] == {"jsonrpc": "2.0", "id": 1, "result": {}}
    assert parsed[1] == {"jsonrpc": "2.0", "id": 2, "result": {}}
    assert parsed[2]["error"]["code"] == -32600

    notif_only = server.handle_line(
        json.dumps([{"jsonrpc": "2.0", "method": "notifications/initialized"}])
    )
    assert notif_only is None

    empty_batch = server.handle_line("[]")
    assert empty_batch is not None
    assert json.loads(empty_batch)["error"]["code"] == -32600

    in_bytes = io.BytesIO(
        b'[{"jsonrpc":"2.0","id":"b1","method":"ping"}]\n'
        b"\x80invalid\n"
        b'{"jsonrpc":"2.0","id":"b2","method":"ping"}\n'
    )
    out_text = io.StringIO()
    server.serve_stdio(in_stream=in_bytes, out_stream=out_text)
    out_lines = [json.loads(line) for line in out_text.getvalue().splitlines() if line.strip()]
    assert out_lines[0] == [{"jsonrpc": "2.0", "id": "b1", "result": {}}]
    assert out_lines[1]["error"]["code"] == -32700
    assert out_lines[2] == {"jsonrpc": "2.0", "id": "b2", "result": {}}


def test_security_invariants_offline_batch_cap_changed_files_and_parent_git(tmp_path: Path) -> None:
    cfg_path = tmp_path / "gate.toml"
    cfg_path.write_text(
        "[router]\n"
        'kind = "rules"\n'
        "\n"
        "[specialists.summarize]\n"
        "enabled = true\n"
        'kind = "ollama_helper"\n',
        encoding="utf-8",
    )
    server = build_mcp_server(
        config=load_config(cfg_path),
        default_workspace=tmp_path,
        err_stream=io.StringIO(),
    )
    assert "summarize" not in server.built.gate.specialists
    pf_resp = _rpc(
        server,
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "gate_preflight", "arguments": {"text": "Streść ten tekst proszę"}},
        },
    )
    assert pf_resp is not None
    pf_data, pf_err = _tool_payload(pf_resp)
    assert pf_err is False
    assert pf_data["route"] == "assist"
    assert pf_data["completed"] is False

    oversized_batch = server.handle_line(
        json.dumps([{"jsonrpc": "2.0", "id": i, "method": "ping"} for i in range(40)])
    )
    assert oversized_batch is not None
    assert json.loads(oversized_batch)["error"]["code"] == -32600

    tight_server = MCPServer(
        BuiltGate(gate=Gate(_StubRouter("code_help"), Policy(max_chars=50))),
        default_workspace=tmp_path,
        include_coding_tools=True,
    )
    huge_changed = _rpc(
        tight_server,
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "select_tests",
                "arguments": {
                    "changed_files": ["src/" + "a" * 30 + ".py", "src/" + "b" * 30 + ".py"]
                },
            },
        },
    )
    assert huge_changed is not None
    hc_data, hc_err = _tool_payload(huge_changed)
    assert hc_err is True
    assert hc_data["error"] == "input_too_long"

    parent_repo = tmp_path / "parent_repo"
    sub_ws = parent_repo / "sub"
    sibling = parent_repo / "sibling"
    sub_ws.mkdir(parents=True)
    sibling.mkdir(parents=True)
    (sub_ws / "inside.py").write_text("x = 1\n", encoding="utf-8")
    (sibling / "secret_sibling.py").write_text("y = 2\n", encoding="utf-8")
    git_bin = shutil.which("git")
    assert git_bin is not None
    subprocess.run([git_bin, "init", str(parent_repo)], check=True, capture_output=True)
    subprocess.run(
        [git_bin, "-C", str(parent_repo), "config", "user.email", "t@example.com"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [git_bin, "-C", str(parent_repo), "config", "user.name", "Test"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [git_bin, "-C", str(parent_repo), "add", "."],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [git_bin, "-C", str(parent_repo), "commit", "-m", "parent secret commit"],
        check=True,
        capture_output=True,
    )

    sub_server = build_mcp_server(default_workspace=sub_ws)
    repo_resp = _rpc(
        sub_server,
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "repo_context", "arguments": {}},
        },
    )
    assert repo_resp is not None
    repo_data, repo_err = _tool_payload(repo_resp)
    assert repo_err is False
    dumped = json.dumps(repo_data)
    assert "inside.py" in dumped
    assert "secret_sibling.py" not in dumped
    assert "parent secret commit" not in dumped


def test_security_runtime_errors_and_secret_redaction_never_crash_stdio(tmp_path: Path) -> None:
    class _BrokenNanSolve:
        name = "detect_language"
        mode: SpecialistMode = "solve"

        def can_handle(self, request: Request) -> str | None:
            del request
            return None

        def run(self, request: Request) -> SpecialistOutcome:
            del request
            return SpecialistOutcome(
                specialist=self.name,
                mode="solve",
                accepted=True,
                reason="ok",
                model_version="v1",
                payload={"score": float("nan")},
            )

    class _OsErrorRouter:
        labels: tuple[str, ...] = ("code_help", "other")
        model_version = "err-router"

        def predict(self, text: str) -> Prediction:
            del text
            raise OSError("failed with sk-secret12345678901234567890")

    err_buf = io.StringIO()
    nan_server = MCPServer(
        BuiltGate(
            gate=Gate(
                _StubRouter("detect_language"),
                Policy(),
                specialists={"detect_language": _BrokenNanSolve()},
            )
        ),
        default_workspace=tmp_path,
        err_stream=err_buf,
    )
    nan_reply = nan_server.handle_line(
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "detect_language", "arguments": {"target_text": "hi"}},
            }
        )
    )
    assert nan_reply is not None
    assert json.loads(nan_reply)["error"]["code"] == -32603

    pf_err_server = MCPServer(
        BuiltGate(gate=Gate(_OsErrorRouter(), Policy())),
        default_workspace=tmp_path,
        err_stream=err_buf,
    )
    pf_resp = _rpc(
        pf_err_server,
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "gate_preflight", "arguments": {"text": "hello"}},
        },
    )
    assert pf_resp is not None
    pf_data, is_err = _tool_payload(pf_resp)
    assert is_err is True
    assert "sk-secret12345678901234567890" not in json.dumps(pf_data)
    assert "[REDACTED_SECRET]" in pf_data["error"]

    secret_method = _rpc(
        pf_err_server,
        {"jsonrpc": "2.0", "id": 3, "method": "bad/sk-secret12345678901234567890"},
    )
    assert secret_method is not None
    assert "sk-secret12345678901234567890" not in json.dumps(secret_method)

    bad_notif = _rpc(
        pf_err_server,
        {"jsonrpc": "2.0", "method": "notifications/initialized", "params": [1, 2]},
    )
    assert bad_notif is None
