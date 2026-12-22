"""Tests for the read-only search_code enrich specialist."""

from pathlib import Path

import pytest

from windup_gate.gate import Gate
from windup_gate.policy import Policy
from windup_gate.specialists.base import SpecialistInputError
from windup_gate.specialists.search_code import SearchCodeSettings, SearchCodeSpecialist
from windup_gate.types import Prediction, Request


class _StubRouter:
    labels: tuple[str, ...] = ("code_help", "other")
    model_version = "stub-router"

    def predict(self, text: str) -> Prediction:
        return Prediction("code_help", 0.9, 0.5, "stub-router", {"code_help": 0.9})


def _create_sample_files(root: Path) -> None:
    (root / "src").mkdir(parents=True)
    (root / "src" / "app.py").write_text(
        "def hello():\n    print('Hello, World!')\n    return 42\n", encoding="utf-8"
    )
    (root / "src" / "utils.py").write_text(
        "def calculate_sum(a, b):\n    return a + b\n", encoding="utf-8"
    )
    (root / "README.md").write_text(
        "# Sample Project\n\nThis is a sample application.\n", encoding="utf-8"
    )
    (root / "config.json").write_text('{"debug": true, "port": 8080}\n', encoding="utf-8")
    # Sensitive and ignored files that must never appear in results
    (root / ".env").write_text("API_KEY=sk-1234567890abcdef\n", encoding="utf-8")
    (root / ".env.local").write_text("TOKEN=secretvalue123\n", encoding="utf-8")
    (root / "server.key").write_text("PRIVATE KEY DATA\n", encoding="utf-8")
    (root / "cert.pem").write_text("CERTIFICATE DATA\n", encoding="utf-8")
    (root / "data" / "private").mkdir(parents=True)
    (root / "data" / "private" / "logs.jsonl").write_text(
        '{"text": "secret prompt"}\n', encoding="utf-8"
    )
    (root / "node_modules" / "pkg").mkdir(parents=True)
    (root / "node_modules" / "pkg" / "index.js").write_text(
        "console.log('hello');\n", encoding="utf-8"
    )
    (root / "__pycache__").mkdir(parents=True)
    (root / "__pycache__" / "app.cpython-313.pyc").write_bytes(b"\x00\x01\x02")


def test_search_code_finds_match_by_content(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    _create_sample_files(workspace)

    specialist = SearchCodeSpecialist()
    outcome = specialist.run(Request("calculate_sum", workspace=workspace))

    assert outcome.accepted is True
    assert outcome.mode == "enrich"
    assert outcome.specialist == "search_code"
    assert outcome.reason == "code_match"
    assert outcome.payload == {}
    assert len(outcome.context) >= 1

    # Should find utils.py which contains calculate_sum
    found_utils = any("utils.py" in item.path for item in outcome.context if item.path)
    assert found_utils

    # Should find the snippet with the function
    for item in outcome.context:
        if item.path and "utils.py" in item.path:
            assert item.kind == "file_slice"
            assert "calculate_sum" in item.content
            assert item.start_line is not None
            assert item.end_line is not None
            assert item.score is not None
            assert item.score > 0
            break


def test_search_code_finds_match_by_file_name(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    _create_sample_files(workspace)

    specialist = SearchCodeSpecialist()
    outcome = specialist.run(Request("app.py", workspace=workspace))

    assert outcome.accepted is True
    assert len(outcome.context) >= 1

    # Should find app.py by name
    found_app = any("app.py" in item.path for item in outcome.context if item.path)
    assert found_app


def test_search_code_no_match_abstains(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    _create_sample_files(workspace)

    specialist = SearchCodeSpecialist()
    outcome = specialist.run(Request("nonexistent_function_xyz", workspace=workspace))

    assert outcome.accepted is False
    assert outcome.reason == "no_code_match"
    assert outcome.context == ()
    assert outcome.payload == {}


def test_search_code_can_handle_and_missing_workspace(tmp_path):
    specialist = SearchCodeSpecialist()
    assert specialist.can_handle(Request("help")) == "workspace_required"
    assert (
        specialist.can_handle(Request("help", workspace=tmp_path / "missing"))
        == "workspace_not_found"
    )
    with pytest.raises(SpecialistInputError, match="workspace_required"):
        specialist.run(Request("help"))
    with pytest.raises(SpecialistInputError, match="workspace_not_found"):
        specialist.run(Request("help", workspace=tmp_path / "missing"))


def test_search_code_skips_sensitive_and_ignored_files(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    _create_sample_files(workspace)

    specialist = SearchCodeSpecialist()
    # Search for something that would be in sensitive files
    outcome = specialist.run(Request("API_KEY", workspace=workspace))

    # Should not find anything in .env files
    for item in outcome.context:
        if item.path:
            assert ".env" not in item.path
            assert ".key" not in item.path
            assert ".pem" not in item.path
            assert "data/private" not in item.path
            assert "node_modules" not in item.path
            assert "__pycache__" not in item.path

    # Also search for something in node_modules
    outcome2 = specialist.run(Request("console.log", workspace=workspace))
    for item in outcome2.context:
        if item.path:
            assert "node_modules" not in item.path


def test_search_code_skips_escaping_symlinks(tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("TOP_SECRET_CONTENT\n", encoding="utf-8")
    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    (outside_dir / "leak.py").write_text("def leak(): pass\n", encoding="utf-8")

    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "safe.py").write_text("def safe(): pass\n", encoding="utf-8")
    (workspace / "escape.txt").symlink_to(outside)
    (workspace / "escape_dir").symlink_to(outside_dir)

    specialist = SearchCodeSpecialist()
    outcome = specialist.run(Request("TOP_SECRET", workspace=workspace))

    # Should not find the secret from outside
    for item in outcome.context:
        if item.path:
            assert "escape" not in item.path
            assert "leak" not in item.path

    outcome2 = specialist.run(Request("leak", workspace=workspace))
    for item in outcome2.context:
        if item.path:
            assert "escape" not in item.path
            assert "leak" not in item.path


def test_search_code_respects_max_results(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    # Create many files with the same content
    for i in range(10):
        (workspace / f"file_{i}.py").write_text(
            f"def func_{i}():\n    return {i}\n", encoding="utf-8"
        )

    specialist = SearchCodeSpecialist(SearchCodeSettings(max_results=3))
    outcome = specialist.run(Request("def func_", workspace=workspace))

    assert outcome.accepted is True
    assert len(outcome.context) <= 3


def test_search_code_respects_max_chars_per_result(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    # Create a file with very long lines
    long_content = "\n".join(f"line_{i}: {'x' * 100}" for i in range(50))
    (workspace / "long.py").write_text(long_content, encoding="utf-8")

    specialist = SearchCodeSpecialist(
        SearchCodeSettings(max_chars_per_result=200, context_radius_lines=10)
    )
    outcome = specialist.run(Request("line_25", workspace=workspace))

    assert outcome.accepted is True
    for item in outcome.context:
        if item.content:
            assert len(item.content) <= 200


def test_search_code_redacts_secrets_in_snippets(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "config.py").write_text(
        "API_KEY = 'sk-1234567890abcdef'\nDATABASE_URL = 'postgres://user:pass@localhost/db'\n",
        encoding="utf-8",
    )

    specialist = SearchCodeSpecialist()
    outcome = specialist.run(Request("API_KEY", workspace=workspace))

    assert outcome.accepted is True
    for item in outcome.context:
        if item.content:
            assert "sk-1234567890abcdef" not in item.content
            assert "[REDACTED_SECRET]" in item.content or "API_KEY" in item.content


def test_search_code_through_gate_and_budget_enforcement(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    _create_sample_files(workspace)

    gate = Gate(_StubRouter(), specialists={"code_help": SearchCodeSpecialist()})
    decision = gate.analyze(Request("calculate_sum", workspace=workspace))
    assert decision.route == "enrich"
    assert decision.completed is False
    assert decision.handler == "search_code"
    assert len(decision.context) >= 1

    # Test budget enforcement
    tight_gate = Gate(
        _StubRouter(),
        Policy(max_context_chars=50),
        specialists={"code_help": SearchCodeSpecialist()},
    )
    over_budget = tight_gate.analyze(Request("calculate_sum", workspace=workspace))
    assert over_budget.route == "fallback"
    assert over_budget.reason == "context_budget_exceeded"


def test_search_code_empty_query_abstains(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    _create_sample_files(workspace)

    specialist = SearchCodeSpecialist()
    outcome = specialist.run(Request("   ", workspace=workspace))

    assert outcome.accepted is False
    assert outcome.reason == "empty_query"


def test_search_code_skips_binary_files(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "image.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
    (workspace / "data.bin").write_bytes(b"\x00\x01\x02\x03\x04\x05")
    (workspace / "text.py").write_text("def hello(): pass\n", encoding="utf-8")

    specialist = SearchCodeSpecialist()
    outcome = specialist.run(Request("hello", workspace=workspace))

    assert outcome.accepted is True
    for item in outcome.context:
        if item.path:
            assert not item.path.endswith(".png")
            assert not item.path.endswith(".bin")


@pytest.mark.parametrize(
    "kwargs,match",
    [
        ({"max_results": 0}, "max_results"),
        ({"max_results": True}, "max_results"),
        ({"max_chars_per_result": 0}, "max_chars_per_result"),
        ({"max_chars_per_result": False}, "max_chars_per_result"),
        ({"context_radius_lines": 0}, "context_radius_lines"),
        ({"context_radius_lines": -1}, "context_radius_lines"),
        ({"max_file_size_bytes": 0}, "max_file_size_bytes"),
    ],
)
def test_search_code_settings_validation(kwargs, match):
    with pytest.raises(ValueError, match=match):
        SearchCodeSettings(**kwargs)


def test_search_code_max_file_size_limit(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    # Create a file larger than the limit
    large_content = "x" * 200
    (workspace / "large.py").write_text(large_content, encoding="utf-8")
    (workspace / "small.py").write_text("def hello(): pass\n", encoding="utf-8")

    specialist = SearchCodeSpecialist(SearchCodeSettings(max_file_size_bytes=100))
    outcome = specialist.run(Request("hello", workspace=workspace))

    # Should find small.py but not large.py (if searching for content in large.py)
    for item in outcome.context:
        if item.path:
            score = item.score if item.score is not None else 0.0
            assert "large.py" not in item.path or score < 1.0
