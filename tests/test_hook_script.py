"""Behavioral checks for the fail-open UserPromptSubmit hook template."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "examples" / "windup-gate-preflight.sh"
BASH = shutil.which("bash") or "/bin/bash"


@pytest.fixture
def gate_stub(tmp_path: Path):
    record = tmp_path / "args.json"
    stub = tmp_path / "windup-gate"
    stub.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "with open(os.environ['RECORD_FILE'], 'w', encoding='utf-8') as handle:\n"
        "    json.dump(sys.argv[1:], handle)\n"
        "payload = {'route': os.environ.get('STUB_ROUTE', 'assist')}\n"
        "if 'STUB_CONTEXT_BLOCK' in os.environ:\n"
        "    payload['context_block'] = os.environ['STUB_CONTEXT_BLOCK']\n"
        "print(json.dumps(payload))\n"
        "raise SystemExit(int(os.environ.get('STUB_EXIT_CODE', '0')))\n",
        encoding="utf-8",
    )
    stub.chmod(0o755)
    return stub, record


def _run_hook(payload: str, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [BASH, str(HOOK)],
        input=payload,
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )


def test_hook_fails_open_when_home_and_socket_cannot_be_resolved(gate_stub, tmp_path):
    stub, record = gate_stub
    env = {
        "PATH": os.environ["PATH"],
        "WINDUP_GATE_BIN": str(stub),
        "RECORD_FILE": str(record),
    }
    result = _run_hook(json.dumps({"prompt": "hello", "cwd": str(tmp_path)}), env)
    assert result.returncode == 0
    assert result.stdout == ""
    assert result.stderr == ""
    assert not record.exists()


def test_hook_preserves_trailing_newlines_in_prompt(gate_stub, tmp_path):
    stub, record = gate_stub
    socket = str(tmp_path / "gate.sock")
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path),
        "WINDUP_GATE_BIN": str(stub),
        "WINDUP_GATE_SOCKET": socket,
        "RECORD_FILE": str(record),
    }
    prompt = "hello\n\n"
    result = _run_hook(json.dumps({"prompt": prompt, "cwd": str(tmp_path)}), env)
    assert result.returncode == 0, result.stderr
    args = json.loads(record.read_text(encoding="utf-8"))
    assert args == [
        "preflight",
        "--socket",
        socket,
        "--timeout",
        "1.5",
        "--include-context-block",
        "--workspace",
        str(tmp_path),
        "--",
        prompt,
    ]


def test_hook_fails_open_on_nul_in_workspace(gate_stub, tmp_path):
    stub, record = gate_stub
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path),
        "WINDUP_GATE_BIN": str(stub),
        "WINDUP_GATE_SOCKET": str(tmp_path / "gate.sock"),
        "RECORD_FILE": str(record),
    }
    result = _run_hook(json.dumps({"prompt": "hello", "cwd": "a\u0000b"}), env)
    assert result.returncode == 0
    assert result.stdout == ""
    assert result.stderr == ""
    assert not record.exists()


def test_hook_fails_open_when_cli_exits_nonzero_with_stdout(gate_stub, tmp_path):
    stub, record = gate_stub
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path),
        "WINDUP_GATE_BIN": str(stub),
        "WINDUP_GATE_SOCKET": str(tmp_path / "gate.sock"),
        "RECORD_FILE": str(record),
        "STUB_ROUTE": "enrich",
        "STUB_CONTEXT_BLOCK": "leak",
        "STUB_EXIT_CODE": "1",
    }
    result = _run_hook(json.dumps({"prompt": "hello", "cwd": str(tmp_path)}), env)
    assert result.returncode == 0
    assert result.stdout == ""
    assert result.stderr == ""
    assert record.exists()


def test_hook_uses_xdg_runtime_socket_without_home(gate_stub):
    stub, record = gate_stub
    env = {
        "PATH": os.environ["PATH"],
        "XDG_RUNTIME_DIR": "/run/user/1000",
        "WINDUP_GATE_BIN": str(stub),
        "RECORD_FILE": str(record),
    }
    result = _run_hook(json.dumps({"prompt": "hello\n"}), env)
    assert result.returncode == 0, result.stderr
    args = json.loads(record.read_text(encoding="utf-8"))
    assert args == [
        "preflight",
        "--socket",
        "/run/user/1000/gate.sock",
        "--timeout",
        "1.5",
        "--include-context-block",
        "--",
        "hello\n",
    ]


def test_hook_does_not_truncate_nul_containing_prompt(gate_stub, tmp_path):
    stub, record = gate_stub
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path),
        "WINDUP_GATE_BIN": str(stub),
        "WINDUP_GATE_SOCKET": str(tmp_path / "gate.sock"),
        "RECORD_FILE": str(record),
    }
    result = _run_hook(json.dumps({"prompt": "before\u0000after", "cwd": str(tmp_path)}), env)
    assert result.returncode == 0
    assert result.stdout == ""
    assert result.stderr == ""
    assert not record.exists()
