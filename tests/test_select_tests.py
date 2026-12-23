"""Tests for the read-only select_tests enrich specialist."""

import shutil
import subprocess
from pathlib import Path

import pytest

from windup_gate.config import ConfigError, load_config
from windup_gate.gate import Gate
from windup_gate.policy import Policy
from windup_gate.specialists.base import SpecialistInputError, SpecialistRuntimeError
from windup_gate.specialists.select_tests import (
    SelectTestsSettings,
    SelectTestsSpecialist,
    _module_import_patterns,
    _source_module_names,
)
from windup_gate.types import Prediction, Request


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
    repo.mkdir(parents=True, exist_ok=True)
    _git("init", str(repo))
    _git("-C", str(repo), "config", "user.email", "test@example.com")
    _git("-C", str(repo), "config", "user.name", "Test User")


def _commit_all(repo: Path, message: str = "initial") -> None:
    _git("-C", str(repo), "add", "-A")
    _git("-C", str(repo), "commit", "-m", message)


def _make_repo(tmp_path: Path, files: dict[str, str]) -> Path:
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    for rel, content in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    _commit_all(repo)
    return repo


def _write(repo: Path, rel: str, content: str) -> None:
    target = repo / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def _specialist_toml(tmp_path: Path, body: str) -> Path:
    cfg_dir = tmp_path / "conf"
    cfg_dir.mkdir(exist_ok=True)
    cfg = cfg_dir / "gate.toml"
    cfg.write_text(f"[specialists.translate]\n{body.strip()}\n", encoding="utf-8")
    return cfg


def test_select_tests_matches_by_name_convention(tmp_path):
    repo = _make_repo(
        tmp_path,
        {
            "src/pkg/calc.py": "def add(a, b):\n    return a + b\n",
            "tests/test_calc.py": "def test_add():\n    assert True\n",
        },
    )
    _write(repo, "src/pkg/calc.py", "def add(a, b):\n    return a + b + 0\n")

    outcome = SelectTestsSpecialist().run(Request("co zmienić?", workspace=repo))

    assert outcome.accepted is True
    assert outcome.mode == "enrich"
    assert outcome.specialist == "select_tests"
    assert outcome.reason == "related_tests_found"
    assert outcome.payload == {}
    assert len(outcome.context) == 1
    item = outcome.context[0]
    assert item.kind == "file_path"
    assert item.source == "select_tests"
    assert item.path == "tests/test_calc.py"
    assert item.score == 2.0
    assert "test name matches src/pkg/calc.py" in item.content


def test_select_tests_matches_by_import_and_strips_src_layout(tmp_path):
    repo = _make_repo(
        tmp_path,
        {
            "src/pkg/billing.py": "def total():\n    return 1\n",
            "tests/test_invoices.py": "from pkg.billing import total\n",
        },
    )
    _write(repo, "src/pkg/billing.py", "def total():\n    return 2\n")

    outcome = SelectTestsSpecialist().run(Request("zmiana", workspace=repo))

    assert outcome.accepted is True
    assert len(outcome.context) == 1
    item = outcome.context[0]
    assert item.path == "tests/test_invoices.py"
    assert item.kind == "file_path"
    assert item.score == 1.0
    assert "imports pkg.billing for src/pkg/billing.py" in item.content


@pytest.mark.parametrize(
    "content",
    [
        "from pkg.billing import total\n",
        "from pkg.billing.sub import x\n",
        "import pkg.billing\n",
        "import pkg.billing as billing\n",
        "import os, pkg.billing\n",
        "import pkg.billing  # noqa: F401\n",
        "import pkg.billing, os\n",
        "from pkg import billing\n",
        "from pkg import (\n    billing,\n    other,\n)\n",
    ],
)
def test_select_tests_import_patterns(tmp_path, content):
    repo = _make_repo(
        tmp_path,
        {
            "src/pkg/billing.py": "def total():\n    return 1\n",
            "tests/test_anything.py": content,
        },
    )
    _write(repo, "src/pkg/billing.py", "def total():\n    return 2\n")

    outcome = SelectTestsSpecialist().run(Request("zmiana", workspace=repo))

    assert outcome.accepted is True
    assert [item.path for item in outcome.context] == ["tests/test_anything.py"]
    assert outcome.context[0].score == 1.0


@pytest.mark.parametrize(
    "content",
    [
        "import pkg.calculator\n",
        "from pkg import calculator\n",
        "from pkg.calculator import x\n",
        "import pkg.calc_extra\n",
        "from otherpkg.calc import x\n",
    ],
)
def test_select_tests_import_patterns_do_not_false_positive(tmp_path, content):
    repo = _make_repo(
        tmp_path,
        {
            "src/pkg/calc.py": "def add(a, b):\n    return a + b\n",
            "tests/test_anything.py": content,
        },
    )
    _write(repo, "src/pkg/calc.py", "def add(a, b):\n    return a + b + 0\n")

    outcome = SelectTestsSpecialist().run(Request("zmiana", workspace=repo))

    assert outcome.accepted is False
    assert outcome.reason == "no_related_tests"


def test_select_tests_ranks_best_match_first_and_respects_max_results(tmp_path):
    repo = _make_repo(
        tmp_path,
        {
            "src/pkg/calc.py": "def add(a, b):\n    return a + b\n",
            "pkg/calc_test.py": "def test_x():\n    pass\n",
            "tests/test_calc.py": (
                "from pkg.calc import add\n\ndef test_add():\n    assert add(1, 2) == 3\n"
            ),
            "tests/test_unrelated.py": "def test_other():\n    pass\n",
        },
    )
    _write(repo, "src/pkg/calc.py", "def add(a, b):\n    return a + b + 0\n")

    outcome = SelectTestsSpecialist(SelectTestsSettings(max_results=2)).run(
        Request("zmiana", workspace=repo)
    )

    assert outcome.accepted is True
    assert len(outcome.context) == 2
    paths = [item.path for item in outcome.context]
    assert paths == ["tests/test_calc.py", "pkg/calc_test.py"]
    assert outcome.context[0].score == 3.0
    assert outcome.context[1].score == 2.0


def test_select_tests_uses_explicit_changed_files_without_git(tmp_path):
    workspace = tmp_path / "plain"
    _write(workspace, "pkg/util.py", "def helper():\n    return 1\n")
    _write(workspace, "tests/test_util.py", "from pkg.util import helper\n")

    specialist = SelectTestsSpecialist()
    outcome = specialist.run(
        Request(
            "sprawdź testy",
            workspace=workspace,
            extra={"changed_files": ["./pkg/util.py", "pkg/util.py"]},
        )
    )

    assert outcome.accepted is True
    assert len(outcome.context) == 1
    item = outcome.context[0]
    assert item.path == "tests/test_util.py"
    assert item.score == 3.0
    assert "test name matches pkg/util.py" in item.content
    assert "imports pkg.util for pkg/util.py" in item.content


@pytest.mark.parametrize(
    "raw",
    [
        "pkg/util.py",
        {"path": "pkg/util.py"},
        [1],
        [""],
        ["   "],
        ["pkg/util.py", None],
        ["../outside.py"],
        ["pkg/../outside.py"],
        ["/abs/pkg/util.py"],
        ["bad\x00name.py"],
    ],
)
def test_select_tests_rejects_invalid_explicit_changed_files(tmp_path, raw):
    workspace = tmp_path / "ws"
    workspace.mkdir()

    with pytest.raises(SpecialistInputError):
        SelectTestsSpecialist().run(
            Request("testy", workspace=workspace, extra={"changed_files": raw})
        )


def test_select_tests_explicit_empty_or_sensitive_only_abstains(tmp_path):
    workspace = tmp_path / "ws"
    _write(workspace, ".env", "API_KEY=sk-1234567890abcdef\n")
    _write(workspace, "data/private/test_hidden.py", "from pkg.secret import x\n")

    specialist = SelectTestsSpecialist()
    empty = specialist.run(Request("testy", workspace=workspace, extra={"changed_files": []}))
    assert empty.accepted is False
    assert empty.reason == "no_changed_files"

    sensitive = specialist.run(
        Request(
            "testy",
            workspace=workspace,
            extra={"changed_files": [".env", "data/private/x.py"]},
        )
    )
    assert sensitive.accepted is False
    assert sensitive.reason == "no_changed_files"


def test_select_tests_filters_sensitive_entry_but_keeps_valid_one(tmp_path):
    workspace = tmp_path / "ws"
    _write(workspace, "pkg/util.py", "def helper():\n    return 1\n")
    _write(workspace, "tests/test_util.py", "def test_helper():\n    pass\n")

    outcome = SelectTestsSpecialist().run(
        Request(
            "testy",
            workspace=workspace,
            extra={"changed_files": [".env", "pkg/util.py"]},
        )
    )

    assert outcome.accepted is True
    assert [item.path for item in outcome.context] == ["tests/test_util.py"]


def test_select_tests_clean_repo_abstains_with_no_changed_files(tmp_path):
    repo = _make_repo(
        tmp_path,
        {
            "src/pkg/calc.py": "def add(a, b):\n    return a + b\n",
            "tests/test_calc.py": "def test_add():\n    pass\n",
        },
    )

    outcome = SelectTestsSpecialist().run(Request("testy", workspace=repo))

    assert outcome.accepted is False
    assert outcome.reason == "no_changed_files"
    assert outcome.context == ()


def test_select_tests_no_related_tests_abstains(tmp_path):
    repo = _make_repo(
        tmp_path,
        {
            "src/pkg/calc.py": "def add(a, b):\n    return a + b\n",
            "tests/test_other.py": "from pkg.other import thing\n",
            "README.md": "# Docs\n",
        },
    )
    _write(repo, "src/pkg/calc.py", "def add(a, b):\n    return a + b + 0\n")

    outcome = SelectTestsSpecialist().run(Request("testy", workspace=repo))

    assert outcome.accepted is False
    assert outcome.reason == "no_related_tests"
    assert outcome.context == ()


def test_select_tests_non_python_changed_file_abstains(tmp_path):
    repo = _make_repo(tmp_path, {"README.md": "# Docs\n"})
    _write(repo, "README.md", "# Updated\n")

    outcome = SelectTestsSpecialist().run(Request("testy", workspace=repo))

    assert outcome.accepted is False
    assert outcome.reason == "no_related_tests"


def test_select_tests_non_git_workspace_abstains(tmp_path):
    workspace = tmp_path / "plain"
    _write(workspace, "pkg/calc.py", "def add(a, b):\n    return a + b\n")
    _write(workspace, "tests/test_calc.py", "def test_add():\n    pass\n")

    outcome = SelectTestsSpecialist().run(Request("testy", workspace=workspace))

    assert outcome.accepted is False
    assert outcome.reason == "not_a_git_repository"


def test_select_tests_detects_staged_changes(tmp_path):
    repo = _make_repo(
        tmp_path,
        {
            "src/pkg/calc.py": "def add(a, b):\n    return a + b\n",
            "tests/test_calc.py": "def test_add():\n    pass\n",
        },
    )
    _write(repo, "src/pkg/calc.py", "def add(a, b):\n    return a + b + 0\n")
    _git("-C", str(repo), "add", "src/pkg/calc.py")

    outcome = SelectTestsSpecialist().run(Request("testy", workspace=repo))

    assert outcome.accepted is True
    assert [item.path for item in outcome.context] == ["tests/test_calc.py"]


def test_select_tests_includes_changed_test_file_itself(tmp_path):
    repo = _make_repo(
        tmp_path,
        {
            "src/pkg/calc.py": "def add(a, b):\n    return a + b\n",
            "tests/test_calc.py": "def test_add():\n    pass\n",
        },
    )
    _write(repo, "tests/test_calc.py", "def test_add():\n    assert True\n")

    outcome = SelectTestsSpecialist().run(Request("testy", workspace=repo))

    assert outcome.accepted is True
    assert [item.path for item in outcome.context] == ["tests/test_calc.py"]
    assert "changed test file tests/test_calc.py" in outcome.context[0].content


def test_select_tests_ignores_sensitive_ignored_and_escaping_test_files(tmp_path):
    outside_dir = tmp_path / "outside"
    outside_dir.mkdir()
    (outside_dir / "test_calc.py").write_text("from pkg.calc import add\n", encoding="utf-8")

    workspace = tmp_path / "ws"
    _write(workspace, "pkg/calc.py", "def add(a, b):\n    return a + b\n")
    _write(workspace, "tests/test_calc.py", "from pkg.calc import add\n")
    _write(workspace, "data/private/test_calc.py", "from pkg.calc import add\n")
    _write(workspace, "node_modules/test_calc.py", "from pkg.calc import add\n")
    _write(workspace, ".venv/test_calc.py", "from pkg.calc import add\n")
    _write(workspace, "tests/.env.py", "from pkg.calc import add\n")
    (workspace / "tests" / "test_escape.py").symlink_to(outside_dir / "test_calc.py")
    (workspace / "escape_dir").symlink_to(outside_dir)

    outcome = SelectTestsSpecialist().run(
        Request("testy", workspace=workspace, extra={"changed_files": ["pkg/calc.py"]})
    )

    assert outcome.accepted is True
    assert [item.path for item in outcome.context] == ["tests/test_calc.py"]


def test_select_tests_skips_oversized_test_files_for_import_scan(tmp_path):
    workspace = tmp_path / "ws"
    _write(workspace, "pkg/calc.py", "def add(a, b):\n    return a + b\n")
    _write(workspace, "tests/test_invoices.py", "from pkg.calc import add\n" + "#" * 200 + "\n")

    outcome = SelectTestsSpecialist(SelectTestsSettings(max_file_size_bytes=50)).run(
        Request("testy", workspace=workspace, extra={"changed_files": ["pkg/calc.py"]})
    )

    assert outcome.accepted is False
    assert outcome.reason == "no_related_tests"


def test_select_tests_handles_package_init_and_lib_layout(tmp_path):
    workspace = tmp_path / "ws"
    _write(workspace, "lib/pkg/__init__.py", "VALUE = 1\n")
    _write(workspace, "lib/pkg/__main__.py", "print('hi')\n")
    _write(workspace, "tests/test_pkg.py", "from pkg import VALUE\n")
    _write(workspace, "tests/test_cli.py", "import pkg.__main__\n")

    outcome = SelectTestsSpecialist().run(
        Request(
            "testy",
            workspace=workspace,
            extra={"changed_files": ["lib/pkg/__init__.py", "lib/pkg/__main__.py"]},
        )
    )

    assert outcome.accepted is True
    paths = {item.path: item for item in outcome.context}
    assert "tests/test_pkg.py" in paths
    assert "tests/test_cli.py" in paths


def test_select_tests_can_handle_and_missing_workspace(tmp_path):
    specialist = SelectTestsSpecialist()
    assert specialist.can_handle(Request("testy")) == "workspace_required"
    assert (
        specialist.can_handle(Request("testy", workspace=tmp_path / "missing"))
        == "workspace_not_found"
    )
    with pytest.raises(SpecialistInputError, match="workspace_required"):
        specialist.run(Request("testy"))
    with pytest.raises(SpecialistInputError, match="workspace_not_found"):
        specialist.run(Request("testy", workspace=tmp_path / "missing"))


def test_select_tests_handles_git_timeout(tmp_path, monkeypatch):
    workspace = tmp_path / "ws"
    _write(workspace, "pkg/calc.py", "def add(a, b):\n    return a + b\n")

    def fake_run(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="git", timeout=0.1)

    monkeypatch.setattr(subprocess, "run", fake_run)
    specialist = SelectTestsSpecialist(SelectTestsSettings(timeout_sec=0.1))
    with pytest.raises(SpecialistRuntimeError, match="timed out"):
        specialist.run(Request("testy", workspace=workspace))


def test_select_tests_missing_git_binary_raises(tmp_path, monkeypatch):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    monkeypatch.setattr(shutil, "which", lambda name: None)

    with pytest.raises(SpecialistRuntimeError, match="git executable not found"):
        SelectTestsSpecialist().run(Request("testy", workspace=workspace))


def test_select_tests_reports_git_diff_failure(tmp_path, monkeypatch):
    from windup_gate.specialists import select_tests

    workspace = tmp_path / "ws"
    workspace.mkdir()
    responses = iter(
        [
            subprocess.CompletedProcess(["git"], 0, stdout="true\n", stderr=""),
            subprocess.CompletedProcess(["git"], 128, stdout="", stderr="fatal: bad index\n"),
        ]
    )
    monkeypatch.setattr(select_tests, "_run_git", lambda *args: next(responses))

    with pytest.raises(SpecialistRuntimeError, match="git diff failed: fatal: bad index"):
        SelectTestsSpecialist().run(Request("testy", workspace=workspace))


def test_select_tests_reports_unexpected_rev_parse_failure(tmp_path, monkeypatch):
    from windup_gate.specialists import select_tests

    workspace = tmp_path / "ws"
    workspace.mkdir()
    monkeypatch.setattr(
        select_tests,
        "_run_git",
        lambda *args: subprocess.CompletedProcess(
            ["git"], 128, stdout="", stderr="fatal: dubious ownership\n"
        ),
    )

    with pytest.raises(SpecialistRuntimeError, match="git rev-parse failed"):
        SelectTestsSpecialist().run(Request("testy", workspace=workspace))


def test_source_module_names_helpers():
    assert _source_module_names(("src", "pkg", "calc.py")) == ("src.pkg.calc", "pkg.calc")
    assert _source_module_names(("lib", "pkg", "__init__.py")) == ("lib.pkg", "pkg")
    assert _source_module_names(("pkg", "calc.py")) == ("pkg.calc",)
    assert _source_module_names(("README.md",)) == ()
    assert _module_import_patterns("calc")


def test_select_tests_through_gate_and_budget_enforcement(tmp_path):
    workspace = tmp_path / "ws"
    _write(workspace, "pkg/calc.py", "def add(a, b):\n    return a + b\n")
    _write(workspace, "tests/test_calc.py", "def test_add():\n    pass\n")
    request = Request(
        "pomoc z kodem", workspace=workspace, extra={"changed_files": ["pkg/calc.py"]}
    )

    gate = Gate(_StubRouter(), specialists={"code_help": SelectTestsSpecialist()})
    decision = gate.analyze(request)
    assert decision.route == "enrich"
    assert decision.completed is False
    assert decision.handler == "select_tests"
    assert len(decision.context) == 1
    assert decision.context[0].path == "tests/test_calc.py"

    tight_gate = Gate(
        _StubRouter(),
        Policy(max_context_chars=10),
        specialists={"code_help": SelectTestsSpecialist()},
    )
    over_budget = tight_gate.analyze(request)
    assert over_budget.route == "fallback"
    assert over_budget.reason == "context_budget_exceeded"


@pytest.mark.parametrize(
    "kwargs,match",
    [
        ({"max_results": 0}, "max_results"),
        ({"max_results": True}, "max_results"),
        ({"max_results": 1.5}, "max_results"),
        ({"timeout_sec": 0}, "timeout_sec"),
        ({"timeout_sec": -1}, "timeout_sec"),
        ({"timeout_sec": float("inf")}, "timeout_sec"),
        ({"timeout_sec": float("nan")}, "timeout_sec"),
        ({"timeout_sec": True}, "timeout_sec"),
        ({"timeout_sec": "1"}, "timeout_sec"),
        ({"max_file_size_bytes": 0}, "max_file_size_bytes"),
        ({"max_file_size_bytes": True}, "max_file_size_bytes"),
    ],
)
def test_select_tests_settings_validation(kwargs, match):
    with pytest.raises(ValueError, match=match):
        SelectTestsSettings(**kwargs)


def test_config_select_tests_defaults_and_overrides(tmp_path):
    from windup_gate.specialists.select_tests import SelectTestsSpecialist

    cfg = _specialist_toml(tmp_path, 'kind = "select_tests"')
    built = load_config(cfg).build_specialists()["translate"]
    assert isinstance(built, SelectTestsSpecialist)
    assert built.settings == SelectTestsSettings()

    custom = _specialist_toml(
        tmp_path,
        'kind = "select_tests"\nmax_results = 4\ntimeout_sec = 1.5\nmax_file_size_bytes = 1000',
    )
    built_custom = load_config(custom).build_specialists()["translate"]
    assert isinstance(built_custom, SelectTestsSpecialist)
    assert built_custom.settings == SelectTestsSettings(
        max_results=4, timeout_sec=1.5, max_file_size_bytes=1000
    )


@pytest.mark.parametrize(
    "body,match",
    [
        ('kind = "select_tests"\nmax_results = 0', "max_results"),
        ('kind = "select_tests"\nmax_results = true', "max_results"),
        ('kind = "select_tests"\ntimeout_sec = 0', "timeout_sec"),
        ('kind = "select_tests"\ntimeout_sec = inf', "timeout_sec"),
        ('kind = "select_tests"\nmax_file_size_bytes = -5', "max_file_size_bytes"),
        ('kind = "select_tests"\ncatalog = "c.json"', "Unknown keys"),
    ],
)
def test_config_rejects_invalid_select_tests_settings(tmp_path, body, match):
    with pytest.raises(ConfigError, match=match):
        load_config(_specialist_toml(tmp_path, body))
