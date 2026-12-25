import pytest

from windup_gate.config import ConfigError, load_config
from windup_gate.gate import Gate
from windup_gate.policy import Policy
from windup_gate.specialists.base import SpecialistInputError
from windup_gate.specialists.localize_error import (
    LocalizeErrorSettings,
    LocalizeErrorSpecialist,
)
from windup_gate.types import Prediction, Request


class _StubRouter:
    labels: tuple[str, ...] = ("code_help", "other")
    model_version = "stub-router"

    def predict(self, text: str) -> Prediction:
        return Prediction("code_help", 0.9, 0.5, "stub-router", {"code_help": 0.9})


def _write(base, rel: str, content: str) -> None:
    target = base / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def _numbered_source(total: int = 20) -> str:
    return "\n".join(f"value_{number} = {number}" for number in range(1, total + 1)) + "\n"


def _traceback(*frames: tuple[str, int, str], exception: str = "ValueError: boom") -> str:
    lines = ["Traceback (most recent call last):"]
    for path, line, function in frames:
        lines.append(f'  File "{path}", line {line}, in {function}')
        lines.append("    pass")
    if exception:
        lines.append(exception)
    return "\n".join(lines)


def _specialist_toml(tmp_path, body: str):
    cfg_dir = tmp_path / "conf"
    cfg_dir.mkdir(exist_ok=True)
    cfg = cfg_dir / "gate.toml"
    cfg.write_text(f"[specialists.translate]\n{body.strip()}\n", encoding="utf-8")
    return cfg


def test_localize_error_returns_local_frame_and_skips_stdlib(tmp_path):
    workspace = tmp_path / "repo"
    source = workspace / "pkg" / "app.py"
    _write(workspace, "pkg/app.py", _numbered_source())
    trace = _traceback(
        ("/usr/lib/python3.13/os.py", 12, "<module>"),
        (str(source), 10, "main"),
    )

    outcome = LocalizeErrorSpecialist().run(Request(trace, workspace=workspace))

    assert outcome.accepted is True
    assert outcome.mode == "enrich"
    assert outcome.specialist == "localize_error"
    assert outcome.reason == "local_frames_found"
    assert outcome.model_version == "localize-error-v1"
    assert outcome.payload == {}
    assert len(outcome.context) == 1
    item = outcome.context[0]
    assert item.kind == "file_slice"
    assert item.source == "localize_error"
    assert item.path == "pkg/app.py"
    assert item.start_line == 5
    assert item.end_line == 15
    assert "Exception: ValueError at line 10 in main" in item.content
    assert "10: value_10 = 10" in item.content
    assert "5: value_5 = 5" in item.content
    assert "15: value_15 = 15" in item.content
    assert "os.py" not in item.content
    assert source.read_text(encoding="utf-8") == _numbered_source()


def test_localize_error_uses_target_text(tmp_path):
    workspace = tmp_path / "repo"
    _write(workspace, "pkg/app.py", _numbered_source())
    trace = _traceback(("pkg/app.py", 3, "run"), exception="KeyError: 'x'")

    outcome = LocalizeErrorSpecialist().run(
        Request("pomóż z błędem", target_text=trace, workspace=workspace)
    )

    assert outcome.accepted is True
    assert len(outcome.context) == 1
    assert outcome.context[0].path == "pkg/app.py"
    assert "KeyError" in outcome.context[0].content


def test_localize_error_resolves_relative_frame_path(tmp_path):
    workspace = tmp_path / "repo"
    _write(workspace, "pkg/app.py", _numbered_source())
    trace = _traceback(("pkg/app.py", 4, "handler"))

    outcome = LocalizeErrorSpecialist().run(Request(trace, workspace=workspace))

    assert outcome.accepted is True
    item = outcome.context[0]
    assert item.path == "pkg/app.py"
    assert item.start_line == 1
    assert item.end_line == 9
    assert "4: value_4 = 4" in item.content


def test_localize_error_abstains_without_traceback(tmp_path):
    workspace = tmp_path / "repo"
    workspace.mkdir()

    outcome = LocalizeErrorSpecialist().run(
        Request("File 'x' is missing; please check.", workspace=workspace)
    )

    assert outcome.accepted is False
    assert outcome.reason == "no_traceback"
    assert outcome.context == ()


def test_localize_error_abstains_when_only_external_frames(tmp_path):
    workspace = tmp_path / "repo"
    _write(workspace, "pkg/app.py", _numbered_source())
    trace = _traceback(
        ("/usr/lib/python3.13/runpy.py", 10, "_run_module_as_main"),
        (str(tmp_path / "site-packages" / "lib" / "mod.py"), 20, "call"),
    )

    outcome = LocalizeErrorSpecialist().run(Request(trace, workspace=workspace))

    assert outcome.accepted is False
    assert outcome.reason == "no_local_frames"


def test_localize_error_skips_escaping_symlink(tmp_path):
    outside = tmp_path / "outside"
    _write(outside, "app.py", _numbered_source())
    workspace = tmp_path / "repo"
    _write(workspace, "pkg/app.py", _numbered_source())
    (workspace / "escape.py").symlink_to(outside / "app.py")
    (workspace / "escape_dir").symlink_to(outside)
    trace = _traceback(
        (str(workspace / "escape.py"), 3, "run"),
        (str(workspace / "escape_dir" / "app.py"), 4, "run"),
    )

    outcome = LocalizeErrorSpecialist().run(Request(trace, workspace=workspace))

    assert outcome.accepted is False
    assert outcome.reason == "no_local_frames"


def test_localize_error_skips_missing_file_and_out_of_range_lines(tmp_path):
    workspace = tmp_path / "repo"
    _write(workspace, "pkg/app.py", _numbered_source(5))
    traces = [
        _traceback((str(workspace / "pkg" / "missing.py"), 2, "run")),
        _traceback(("pkg/app.py", 6, "run")),
        _traceback(("pkg/app.py", 0, "run")),
    ]

    for trace in traces:
        outcome = LocalizeErrorSpecialist().run(Request(trace, workspace=workspace))
        assert outcome.accepted is False
        assert outcome.reason == "no_local_frames"


@pytest.mark.parametrize(
    "rel",
    [".env", ".env.local", "secrets.pem", "server.key", "data/private/secret.py"],
)
def test_localize_error_skips_sensitive_files(tmp_path, rel):
    workspace = tmp_path / "repo"
    _write(workspace, rel, _numbered_source())

    outcome = LocalizeErrorSpecialist().run(
        Request(_traceback((str(workspace / rel), 2, "run")), workspace=workspace)
    )

    assert outcome.accepted is False
    assert outcome.reason == "no_local_frames"


def test_localize_error_skips_symlink_aliases_of_sensitive_files(tmp_path):
    workspace = tmp_path / "repo"
    _write(workspace, ".env", _numbered_source())
    _write(workspace, "pkg/app.py", _numbered_source())
    (workspace / "alias.py").symlink_to(workspace / ".env")
    (workspace / ".env.link").symlink_to(workspace / "pkg" / "app.py")
    trace = _traceback(
        (str(workspace / "alias.py"), 2, "run"),
        (str(workspace / ".env.link"), 2, "run"),
    )

    outcome = LocalizeErrorSpecialist().run(Request(trace, workspace=workspace))

    assert outcome.accepted is False
    assert outcome.reason == "no_local_frames"


def test_localize_error_dedupes_and_respects_max_results(tmp_path):
    workspace = tmp_path / "repo"
    _write(workspace, "pkg/app.py", _numbered_source())
    trace = _traceback(
        ("pkg/app.py", 2, "outer"),
        ("pkg/app.py", 5, "middle"),
        ("pkg/app.py", 5, "middle"),
        ("pkg/app.py", 9, "inner"),
    )

    outcome = LocalizeErrorSpecialist(LocalizeErrorSettings(max_results=2)).run(
        Request(trace, workspace=workspace)
    )

    assert outcome.accepted is True
    assert [item.content.splitlines()[0] for item in outcome.context] == [
        "Exception: ValueError at line 2 in outer",
        "Exception: ValueError at line 5 in middle",
    ]


def test_localize_error_respects_radius_and_file_size_limit(tmp_path):
    workspace = tmp_path / "repo"
    _write(workspace, "pkg/app.py", _numbered_source(10))
    trace = _traceback(("pkg/app.py", 5, "run"))

    small_radius = LocalizeErrorSpecialist(LocalizeErrorSettings(context_radius_lines=1)).run(
        Request(trace, workspace=workspace)
    )
    assert small_radius.accepted is True
    item = small_radius.context[0]
    assert (item.start_line, item.end_line) == (4, 6)

    too_small = LocalizeErrorSpecialist(LocalizeErrorSettings(max_file_size_bytes=10)).run(
        Request(trace, workspace=workspace)
    )
    assert too_small.accepted is False
    assert too_small.reason == "no_local_frames"


def test_localize_error_handles_missing_exception_line_and_chained_trace(tmp_path):
    workspace = tmp_path / "repo"
    _write(workspace, "pkg/app.py", _numbered_source())
    no_exception = _traceback(("pkg/app.py", 2, "run"), exception="")

    no_exception_outcome = LocalizeErrorSpecialist().run(Request(no_exception, workspace=workspace))
    assert no_exception_outcome.accepted is True
    assert "Exception: unknown" in no_exception_outcome.context[0].content

    chained = "\n".join(
        [
            _traceback(("pkg/app.py", 3, "first"), exception="ValueError: first"),
            "",
            "During handling of the above exception, another exception occurred:",
            "",
            _traceback(("pkg/app.py", 7, "second"), exception="TypeError: second"),
        ]
    )
    chained_outcome = LocalizeErrorSpecialist().run(Request(chained, workspace=workspace))
    assert chained_outcome.accepted is True
    assert len(chained_outcome.context) == 2
    assert "TypeError" in chained_outcome.context[0].content
    assert "TypeError" in chained_outcome.context[1].content


def test_localize_error_keeps_qualified_exception_name(tmp_path):
    workspace = tmp_path / "repo"
    _write(workspace, "pkg/app.py", _numbered_source())
    trace = _traceback(
        ("pkg/app.py", 2, "main"),
        exception="json.decoder.JSONDecodeError: Expecting value",
    )

    outcome = LocalizeErrorSpecialist().run(Request(trace, workspace=workspace))

    assert outcome.accepted is True
    assert "Exception: json.decoder.JSONDecodeError at line 2 in main" in (
        outcome.context[0].content
    )


def test_localize_error_keeps_exception_name_per_source(tmp_path):
    workspace = tmp_path / "repo"
    _write(workspace, "pkg/a.py", _numbered_source())
    _write(workspace, "pkg/b.py", _numbered_source())
    text_trace = _traceback(("pkg/a.py", 1, "fa"), exception="ValueError: first")
    target_trace = _traceback(("pkg/b.py", 2, "fb"), exception="KeyError: second")

    outcome = LocalizeErrorSpecialist().run(
        Request(text_trace, target_text=target_trace, workspace=workspace)
    )

    assert outcome.accepted is True
    assert len(outcome.context) == 2
    assert "Exception: ValueError at line 1 in fa" in outcome.context[0].content
    assert "Exception: KeyError at line 2 in fb" in outcome.context[1].content


def test_localize_error_redacts_secrets_in_snippet(tmp_path):
    workspace = tmp_path / "repo"
    _write(workspace, "pkg/app.py", 'API_KEY = "sk-1234567890abcdef"\nvalue = 1\n')
    trace = _traceback(("pkg/app.py", 1, "run"))

    outcome = LocalizeErrorSpecialist().run(Request(trace, workspace=workspace))

    assert outcome.accepted is True
    content = outcome.context[0].content
    assert "[REDACTED_SECRET]" in content
    assert "sk-1234567890abcdef" not in content


def test_localize_error_can_handle_and_missing_workspace(tmp_path):
    specialist = LocalizeErrorSpecialist()
    assert specialist.can_handle(Request("błąd")) == "workspace_required"
    assert (
        specialist.can_handle(Request("błąd", workspace=tmp_path / "missing"))
        == "workspace_not_found"
    )
    with pytest.raises(SpecialistInputError, match="workspace_required"):
        specialist.run(Request("błąd"))
    with pytest.raises(SpecialistInputError, match="workspace_not_found"):
        specialist.run(Request("błąd", workspace=tmp_path / "missing"))


def test_localize_error_through_gate_and_budget(tmp_path):
    workspace = tmp_path / "repo"
    _write(workspace, "pkg/app.py", _numbered_source())
    request = Request(_traceback(("pkg/app.py", 4, "run")), workspace=workspace)

    gate = Gate(_StubRouter(), specialists={"code_help": LocalizeErrorSpecialist()})
    decision = gate.analyze(request)
    assert decision.route == "enrich"
    assert decision.completed is False
    assert decision.handler == "localize_error"
    assert decision.context[0].path == "pkg/app.py"

    tight_gate = Gate(
        _StubRouter(),
        Policy(max_context_chars=10),
        specialists={"code_help": LocalizeErrorSpecialist()},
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
        ({"context_radius_lines": 0}, "context_radius_lines"),
        ({"context_radius_lines": True}, "context_radius_lines"),
        ({"max_file_size_bytes": 0}, "max_file_size_bytes"),
        ({"max_file_size_bytes": True}, "max_file_size_bytes"),
    ],
)
def test_localize_error_settings_validation(kwargs, match):
    with pytest.raises(ValueError, match=match):
        LocalizeErrorSettings(**kwargs)


def test_config_localize_error_defaults_and_overrides(tmp_path):
    cfg = _specialist_toml(tmp_path, 'kind = "localize_error"')
    built = load_config(cfg).build_specialists()["translate"]
    assert isinstance(built, LocalizeErrorSpecialist)
    assert built.settings == LocalizeErrorSettings()

    custom = _specialist_toml(
        tmp_path,
        'kind = "localize_error"\nmax_results = 3\ncontext_radius_lines = 2\n'
        "max_file_size_bytes = 5000",
    )
    built_custom = load_config(custom).build_specialists()["translate"]
    assert isinstance(built_custom, LocalizeErrorSpecialist)
    assert built_custom.settings == LocalizeErrorSettings(
        max_results=3, context_radius_lines=2, max_file_size_bytes=5000
    )


@pytest.mark.parametrize(
    "body,match",
    [
        ('kind = "localize_error"\nmax_results = 0', "max_results"),
        ('kind = "localize_error"\ncontext_radius_lines = 0', "context_radius_lines"),
        ('kind = "localize_error"\nmax_file_size_bytes = -5', "max_file_size_bytes"),
        ('kind = "localize_error"\ntimeout_sec = 1.0', "Unknown keys"),
        ('kind = "localize_error"\ncatalog = "c.json"', "Unknown keys"),
    ],
)
def test_config_rejects_invalid_localize_error_settings(tmp_path, body, match):
    with pytest.raises(ConfigError, match=match):
        load_config(_specialist_toml(tmp_path, body))
