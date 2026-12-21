"""Behavioral checks for the fail-open UserPromptSubmit hook template."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "examples" / "windup-gate-preflight.sh"


@pytest.fixture
def gate_stub(tmp_path: Path):
    record = tmp_path / "args.json"
    stub = tmp_path / "windup-gate"
    stub.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "with open(os.environ['RECORD_FILE'], 'w', encoding='utf-8') as handle:\n"
        "    json.dump(sys.argv[1:], handle)\n"
        "print(json.dumps({'route': 'assist'}))\n",
        encoding="utf-8",
    )
    stub.chmod(0o755)
    return stub, record


def _run_hook(payload: str, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(HOOK)],
        input=payload,
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )


def test_hook_fails_open_when_home_and_socket_cannot_be_resolved(gate_stub):
    stub, record = gate_stub
    env = {
        "PATH": os.environ["PATH"],
        "WINDUP_GATE_BIN": str(stub),
        "RECORD_FILE": str(record),
    }
    result = _run_hook(json.dumps({"prompt": "hello", "cwd": "/tmp"}), env)
    assert result.returncode == 0
    assert result.stdout == ""
    assert result.stderr == ""
    assert not record.exists()


def test_hook_preserves_trailing_newlines_in_prompt(gate_stub):
    stub, record = gate_stub
    env = {
        "PATH": os.environ["PATH"],
        "HOME": os.environ.get("HOME", "/tmp"),
        "WINDUP_GATE_BIN": str(stub),
        "WINDUP_GATE_SOCKET": "/tmp/gate.sock",
        "RECORD_FILE": str(record),
    }
    prompt = "hello\n\n"
    result = _run_hook(json.dumps({"prompt": prompt, "cwd": "/tmp"}), env)
    assert result.returncode == 0, result.stderr
    args = json.loads(record.read_text(encoding="utf-8"))
    assert args == [
        "preflight",
        "--socket",
        "/tmp/gate.sock",
        "--timeout",
        "1.5",
        "--include-context-block",
        "--workspace",
        "/tmp",
        "--",
        prompt,
    ]


def test_hook_does_not_truncate_nul_containing_prompt(gate_stub):
    stub, record = gate_stub
    env = {
        "PATH": os.environ["PATH"],
        "HOME": os.environ.get("HOME", "/tmp"),
        "WINDUP_GATE_BIN": str(stub),
        "WINDUP_GATE_SOCKET": "/tmp/gate.sock",
        "RECORD_FILE": str(record),
    }
    result = _run_hook(json.dumps({"prompt": "before\u0000after", "cwd": "/tmp"}), env)
    assert result.returncode == 0
    assert result.stdout == ""
    assert result.stderr == ""
    assert not record.exists()
