"""Tests for the read-only repo_context enrich specialist and context_block redaction."""

import shutil
import subprocess
from pathlib import Path

import pytest

from windup_gate.cli import format_context_block
from windup_gate.gate import Gate
from windup_gate.policy import Policy
from windup_gate.specialists.base import SpecialistInputError, SpecialistRuntimeError
from windup_gate.specialists.repo_context import RepoContextSettings, RepoContextSpecialist
from windup_gate.types import ContextItem, Decision, Prediction, Request


class _StubRouter:
    labels: tuple[str, ...] = ("code_help", "other")
    model_version = "stub-router"

    def predict(self, text: str) -> Prediction:
        return Prediction("code_help", 0.9, 0.5, "stub-router", {"code_help": 0.9})


def _git(*args: str) -> None:
    git_bin = shutil.which("git")
    assert git_bin is not None
    subprocess.run([git_bin, *args], check=True, capture_output=True)


def _init_git_repo(repo: Path) -> None:
    _git("init", str(repo))
    _git("-C", str(repo), "config", "user.email", "test@example.com")
    _git("-C", str(repo), "config", "user.name", "Test User")


def _create_sample_files(root: Path) -> None:
    (root / "src").mkdir(parents=True)
    (root / "src" / "app.py").write_text("print('hi')\n", encoding="utf-8")
    (root / "README.md").write_text("# Sample\n", encoding="utf-8")
    # Sensitive and ignored files that must never appear in repo_map
    (root / ".env").write_text("API_KEY=sk-1234567890abcdef\n", encoding="utf-8")
    (root / ".env.local").write_text("TOKEN=secretvalue123\n", encoding="utf-8")
    (root / "server.key").write_text("PRIVATE\n", encoding="utf-8")
    (root / "cert.pem").write_text("CERT\n", encoding="utf-8")
    (root / "data" / "private").mkdir(parents=True)
    (root / "data" / "private" / "logs.jsonl").write_text("{}\n", encoding="utf-8")
    (root / "node_modules" / "pkg").mkdir(parents=True)
    (root / "node_modules" / "pkg" / "index.js").write_text("\n", encoding="utf-8")
    (root / "__pycache__").mkdir(parents=True)
    (root / "__pycache__" / "app.cpython-313.pyc").write_bytes(b"\x00")


def test_repo_context_in_git_repo_includes_map_and_git_status(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)
    _create_sample_files(repo)
    (repo / ".gitignore").write_text("ignored.txt\n", encoding="utf-8")
    (repo / "ignored.txt").write_text("skip me\n", encoding="utf-8")

    _git("-C", str(repo), "add", "README.md", ".gitignore")
    _git("-C", str(repo), "commit", "-m", "initial commit")
    (repo / "README.md").write_text("# Updated\n", encoding="utf-8")

    specialist = RepoContextSpecialist()
    outcome = specialist.run(Request("Explain this repository", workspace=repo))

    assert outcome.accepted is True
    assert outcome.mode == "enrich"
    assert outcome.specialist == "repo_context"
    assert outcome.reason == "repo_and_git_context"
    assert outcome.payload == {}
    assert len(outcome.context) == 2

    repo_map = outcome.context[0]
    assert repo_map.kind == "file_path"
    assert repo_map.source == "repo_context"
    assert "README.md" in repo_map.content
    assert "src/app.py" in repo_map.content
    assert ".env" not in repo_map.content
    assert ".env.local" not in repo_map.content
    assert "server.key" not in repo_map.content
    assert "cert.pem" not in repo_map.content
    assert "data/private" not in repo_map.content
    assert "node_modules" not in repo_map.content
    assert "__pycache__" not in repo_map.content
    assert "ignored.txt" not in repo_map.content
    assert ".git" not in repo_map.content.splitlines()

    git_note = outcome.context[1]
    assert git_note.kind == "note"
    assert "git status:" in git_note.content
    assert "README.md" in git_note.content
    assert ".env" not in git_note.content
    assert ".env.local" not in git_note.content
    assert "server.key" not in git_note.content
    assert "cert.pem" not in git_note.content
    assert "data/private" not in git_note.content
    assert "recent commits:" in git_note.content
    assert "initial commit" in git_note.content
    assert "changed files:" in git_note.content


def test_repo_context_in_non_git_directory_returns_repo_map_only(tmp_path):
    workspace = tmp_path / "plain"
    workspace.mkdir()
    _create_sample_files(workspace)

    specialist = RepoContextSpecialist()
    outcome = specialist.run(Request("Show files", workspace=workspace))

    assert outcome.accepted is True
    assert outcome.reason == "repo_map"
    assert len(outcome.context) == 1
    assert outcome.context[0].kind == "file_path"
    assert "src/app.py" in outcome.context[0].content
    assert ".env" not in outcome.context[0].content
    assert "data/private" not in outcome.context[0].content


def test_repo_context_can_handle_and_missing_workspace(tmp_path):
    specialist = RepoContextSpecialist()
    assert specialist.can_handle(Request("help")) == "workspace_required"
    assert (
        specialist.can_handle(Request("help", workspace=tmp_path / "missing"))
        == "workspace_not_found"
    )
    with pytest.raises(SpecialistInputError, match="workspace_required"):
        specialist.run(Request("help"))
    with pytest.raises(SpecialistInputError, match="workspace_not_found"):
        specialist.run(Request("help", workspace=tmp_path / "missing"))


def test_repo_context_skips_escaping_symlinks(tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("TOP_SECRET\n", encoding="utf-8")
    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    (outside_dir / "leak.txt").write_text("LEAK\n", encoding="utf-8")

    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "safe.py").write_text("ok = True\n", encoding="utf-8")
    (workspace / "escape.txt").symlink_to(outside)
    (workspace / "escape_dir").symlink_to(outside_dir)

    outcome = RepoContextSpecialist(RepoContextSettings(include_git=False)).run(
        Request("map", workspace=workspace)
    )
    assert outcome.accepted is True
    content = outcome.context[0].content
    assert "safe.py" in content
    assert "escape.txt" not in content
    assert "escape_dir" not in content
    assert "leak.txt" not in content


def test_repo_context_enforces_max_depth_and_max_files(tmp_path):
    workspace = tmp_path / "ws"
    (workspace / "a" / "b" / "c").mkdir(parents=True)
    (workspace / "top.py").write_text("", encoding="utf-8")
    (workspace / "a" / "one.py").write_text("", encoding="utf-8")
    (workspace / "a" / "b" / "two.py").write_text("", encoding="utf-8")
    (workspace / "a" / "b" / "c" / "deep.py").write_text("", encoding="utf-8")

    shallow = RepoContextSpecialist(
        RepoContextSettings(include_git=False, max_depth=2, max_files=10)
    ).run(Request("map", workspace=workspace))
    assert "top.py" in shallow.context[0].content
    assert "a/one.py" in shallow.context[0].content
    assert "two.py" not in shallow.context[0].content
    assert "deep.py" not in shallow.context[0].content

    capped = RepoContextSpecialist(
        RepoContextSettings(include_git=False, max_depth=4, max_files=2)
    ).run(Request("map", workspace=workspace))
    lines = capped.context[0].content.splitlines()
    assert len(lines) == 3
    assert lines[-1] == "... (+2 more files)"


def test_repo_context_abstains_on_empty_workspace(tmp_path):
    workspace = tmp_path / "empty"
    workspace.mkdir()
    (workspace / ".env").write_text("SECRET=123456\n", encoding="utf-8")

    outcome = RepoContextSpecialist(RepoContextSettings(include_git=False)).run(
        Request("map", workspace=workspace)
    )
    assert outcome.accepted is False
    assert outcome.reason == "empty_workspace"
    assert outcome.context == ()


def test_repo_context_handles_git_timeout(tmp_path, monkeypatch):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "app.py").write_text("pass\n", encoding="utf-8")

    def fake_run(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="git", timeout=0.1)

    monkeypatch.setattr(subprocess, "run", fake_run)
    specialist = RepoContextSpecialist(RepoContextSettings(timeout_sec=0.1))
    with pytest.raises(SpecialistRuntimeError, match="timed out"):
        specialist.run(Request("map", workspace=workspace))


def test_repo_context_handles_missing_git_binary(tmp_path, monkeypatch):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "app.py").write_text("pass\n", encoding="utf-8")

    def fake_run(*args, **kwargs):
        raise FileNotFoundError("git not found")

    monkeypatch.setattr(subprocess, "run", fake_run)
    outcome = RepoContextSpecialist().run(Request("map", workspace=workspace))
    assert outcome.accepted is True
    assert outcome.reason == "repo_map"
    assert outcome.context[0].content == "app.py"
    assert outcome.context[1].kind == "note"
    assert "git unavailable" in outcome.context[1].content


def test_repo_context_through_gate_and_budget_enforcement(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    _create_sample_files(workspace)

    gate = Gate(_StubRouter(), specialists={"code_help": RepoContextSpecialist()})
    decision = gate.analyze(Request("Help with code", workspace=workspace))
    assert decision.route == "enrich"
    assert decision.completed is False
    assert decision.handler == "repo_context"

    tight_gate = Gate(
        _StubRouter(),
        Policy(max_context_chars=15),
        specialists={"code_help": RepoContextSpecialist()},
    )
    over_budget = tight_gate.analyze(Request("Help with code", workspace=workspace))
    assert over_budget.route == "fallback"
    assert over_budget.reason == "context_budget_exceeded"


def test_format_context_block_redacts_secrets_by_default():
    fake_api_key = "sk-" + "proj1234567890abcdef"
    decision = Decision(
        request=Request("Check this"),
        route="enrich",
        reason="repo_and_git_context",
        handler="repo_context",
        context=(
            ContextItem(
                kind="note",
                source="repo_context",
                path="src/config.py",
                content=f"OPENAI_API_KEY={fake_api_key}",
            ),
        ),
    )

    redacted = format_context_block(decision)
    assert fake_api_key not in redacted
    assert "[REDACTED_SECRET]" in redacted
    assert "src/config.py" in redacted

    raw = format_context_block(decision, redact_secrets=False)
    assert fake_api_key in raw


@pytest.mark.parametrize(
    "kwargs,match",
    [
        ({"max_depth": 0}, "max_depth"),
        ({"max_depth": True}, "max_depth"),
        ({"max_files": 0}, "max_files"),
        ({"max_files": False}, "max_files"),
        ({"include_git": "yes"}, "include_git"),
        ({"timeout_sec": 0}, "timeout_sec"),
        ({"timeout_sec": float("inf")}, "timeout_sec"),
        ({"timeout_sec": True}, "timeout_sec"),
    ],
)
def test_repo_context_settings_validation(kwargs, match):
    with pytest.raises(ValueError, match=match):
        RepoContextSettings(**kwargs)


def test_filter_git_status_drops_sensitive_and_renamed_entries():
    from windup_gate.specialists.repo_context import _filter_git_status

    raw = (
        "## main...origin/main\0"
        "?? .env\0"
        "?? data/private/logs.jsonl\0"
        "?? src/safe.py\0"
        "R  config.py\0"
        ".env.local\0"
        "R  docs/new.md\0"
        "docs/old.md\0"
    )
    filtered = _filter_git_status(raw)
    assert filtered == [
        "## main...origin/main",
        "?? src/safe.py",
        "R  docs/old.md -> docs/new.md",
    ]
