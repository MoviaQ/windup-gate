"""Tests for gate.toml configuration loading, validation, and Gate wiring."""

import subprocess
import sys
from pathlib import Path
from typing import cast

import pytest

from windup_gate.cli import main
from windup_gate.config import (
    ConfigError,
    GateConfig,
    LanguageSettings,
    SpecialistConfig,
    ToolHintsSettings,
    build_gate,
    load_config,
)
from windup_gate.specialists.language import WindupLanguageSpecialist
from windup_gate.specialists.tool_hints import ToolHintsSpecialist
from windup_gate.tools import SelectorSettings
from windup_gate.training import train
from windup_gate.types import Request, RouterKind

DATA = Path(__file__).resolve().parents[1] / "data" / "demo"


def test_load_valid_gate_toml_resolves_paths_and_policy(tmp_path):
    cfg_dir = tmp_path / "conf"
    cfg_dir.mkdir()
    cfg = cfg_dir / "gate.toml"
    cfg.write_text(
        """
[router]
model = "models/intent-calibrated.joblib"

[policy]
min_score = 0.7
min_margin = 0.2
enrich_min_score = 0.45
enrich_min_margin = 0.1
max_chars = 10000
max_context_chars = 6000
max_context_items = 5
fallback_label = "abstain"
allowed_labels = ["detect_language", "code_search", "abstain"]

[specialists.detect_language]
enabled = true
kind = "windup_language"
model = "../weights/model.pt"

[specialists.disabled_lang]
enabled = false
kind = "windup_language"
""".strip(),
        encoding="utf-8",
    )

    loaded = load_config(cfg)
    assert loaded.router_model == cfg_dir.resolve() / "models" / "intent-calibrated.joblib"
    assert loaded.policy.min_score == 0.7
    assert loaded.policy.min_margin == 0.2
    assert loaded.policy.enrich_min_score == 0.45
    assert loaded.policy.enrich_min_margin == 0.1
    assert loaded.policy.max_chars == 10_000
    assert loaded.policy.max_context_chars == 6_000
    assert loaded.policy.max_context_items == 5
    assert loaded.policy.fallback_label == "abstain"
    assert loaded.policy.allowed_labels == frozenset({"detect_language", "code_search", "abstain"})
    assert len(loaded.specialists) == 2

    built = loaded.build_specialists()
    assert set(built) == {"detect_language"}
    assert "disabled_lang" not in built
    lang = built["detect_language"]
    assert isinstance(lang, WindupLanguageSpecialist)
    assert lang.model_path == (cfg_dir.resolve() / ".." / "weights" / "model.pt")


def test_load_minimal_empty_toml_uses_defaults(tmp_path):
    cfg = tmp_path / "gate.toml"
    cfg.write_text("[router]\n", encoding="utf-8")
    loaded = load_config(cfg)
    assert loaded.router_model == tmp_path.resolve() / "models" / "intent.joblib"
    assert loaded.policy.min_score == 0.6
    assert loaded.specialists == ()


def test_policy_overrides_merge_raw_without_silent_clamping(tmp_path):
    explicit_cfg = tmp_path / "explicit.toml"
    explicit_cfg.write_text(
        "[policy]\nmin_score = 0.7\nenrich_min_score = 0.45\n", encoding="utf-8"
    )
    loaded = load_config(explicit_cfg)
    with pytest.raises(ConfigError, match="enrich_min_score must be <= min_score"):
        loaded.build_policy({"min_score": 0.3})

    implicit_cfg = tmp_path / "implicit.toml"
    implicit_cfg.write_text("[policy]\nmin_score = 0.3\n", encoding="utf-8")
    raised = load_config(implicit_cfg).build_policy({"min_score": 0.9})
    assert raised.min_score == 0.9
    assert raised.enrich_min_score == 0.4


@pytest.mark.parametrize(
    "content,match",
    [
        ("not = [valid toml", "Invalid TOML"),
        ("[unknown_section]\na = 1", "Unknown keys"),
        ("[router]\nextra = 1", "Unknown keys"),
        ("[router]\nmodel = ''", "nonempty string"),
        ("[policy]\ntypo = 0.5", "Unknown keys"),
        ("[policy]\nmin_score = '0.5'", "must be a number"),
        ("[policy]\nmin_score = true", "must be a number"),
        ("[policy]\nmax_chars = true", "must be an integer"),
        ("[policy]\nmin_score = 0.3\nenrich_min_score = 0.5", "enrich_min_score"),
        ("[policy]\nallowed_labels = 'other'", "nonempty list"),
        ("[specialists.lang]\nkind = 'unknown_kind'", "Unsupported specialist kind"),
        ("[specialists.lang]\nkind = 'windup_language'\nenabled = 'yes'", "boolean"),
        ("[specialists.lang]\nkind = 'windup_language'\nenabled = true", "requires 'model'"),
        ("[specialists.lang]\nkind = 'windup_language'\nmodel = 'm.pt'\nextra = 1", "Unknown keys"),
    ],
)
def test_load_config_rejects_malformed_or_unknown_settings(tmp_path, content, match):
    cfg = tmp_path / "gate.toml"
    cfg.write_text(content, encoding="utf-8")
    with pytest.raises(ConfigError, match=match):
        load_config(cfg)


def test_load_config_missing_file_raises_config_error(tmp_path):
    with pytest.raises(ConfigError, match="Cannot read config"):
        load_config(tmp_path / "missing.toml")


def test_build_gate_handles_present_and_missing_router(tmp_path):
    missing = build_gate(GateConfig(router_model=tmp_path / "missing.joblib"))
    assert missing.router_error is not None
    fallback = missing.gate.analyze(Request("Przetłumacz wiadomość"))
    assert fallback.route == "fallback"
    assert fallback.reason == "intent_model_unavailable"

    model_path = tmp_path / "intent.joblib"
    train(DATA, model_path)
    built = build_gate(GateConfig(router_model=model_path))
    assert built.router_error is None
    decision = built.gate.analyze(Request("Przetłumacz wiadomość na angielski"))
    assert decision.prediction is not None
    assert decision.prediction.label == "translate"


def test_build_gate_validates_specialist_and_policy_labels_against_router(tmp_path):
    model_path = tmp_path / "intent.joblib"
    train(DATA, model_path)

    typo_cfg = GateConfig(
        router_model=model_path,
        specialists=(
            SpecialistConfig(
                label="detect_langauge",
                kind="windup_language",
                enabled=True,
                settings=LanguageSettings(model=tmp_path / "m.pt"),
            ),
        ),
    )
    with pytest.raises(ConfigError, match="detect_langauge"):
        build_gate(typo_cfg)

    bad_fallback = GateConfig(router_model=model_path, policy_overrides={"fallback_label": "nope"})
    with pytest.raises(ConfigError, match="fallback_label"):
        build_gate(bad_fallback)

    bad_allowed = GateConfig(
        router_model=model_path,
        policy_overrides={"allowed_labels": frozenset({"translate", "nonexistent"})},
    )
    with pytest.raises(ConfigError, match="allowed_labels"):
        build_gate(bad_allowed)


def test_importing_windup_gate_stays_lazy_without_sklearn():
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, windup_gate, windup_gate.config; "
            "assert 'sklearn' not in sys.modules and 'torch' not in sys.modules",
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ('kind = "magic"', "kind"),
        ("kind = 3", "kind"),
        ('kind = "rules"\nmodel = "m.joblib"', "model"),
    ],
)
def test_invalid_router_section_is_rejected(tmp_path, body, message):
    cfg = tmp_path / "gate.toml"
    cfg.write_text(f"[router]\n{body}\n", encoding="utf-8")
    with pytest.raises(ConfigError, match=message):
        load_config(cfg)


def test_unknown_router_kind_is_rejected_when_building_directly():
    with pytest.raises(ConfigError, match="kind"):
        build_gate(GateConfig(router_kind=cast(RouterKind, "magic")))


def test_rules_router_builds_without_model_or_sklearn(tmp_path):
    cfg = tmp_path / "gate.toml"
    cfg.write_text('[router]\nkind = "rules"\n', encoding="utf-8")
    code = (
        "import sys; from pathlib import Path; "
        "from windup_gate.config import build_gate, load_config; "
        f"built = build_gate(load_config(Path({str(cfg)!r}))); "
        "assert built.router_error is None and built.gate.router is not None; "
        "assert not {'sklearn', 'joblib'} & set(sys.modules)"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


def test_hybrid_router_from_config(tmp_path):
    model_path = tmp_path / "intent.joblib"
    train(DATA, model_path)
    cfg = tmp_path / "gate.toml"
    cfg.write_text('[router]\nkind = "hybrid"\nmodel = "intent.joblib"\n', encoding="utf-8")
    built = build_gate(load_config(cfg))
    assert built.router_error is None
    decision = built.gate.analyze(Request("Przetłumacz ten list"))
    assert decision.prediction is not None
    assert decision.prediction.score_kind == "rule_match"
    assert decision.prediction.model_version.startswith("hybrid(")


def test_hybrid_with_missing_model_does_not_degrade_to_rules(tmp_path):
    built = build_gate(GateConfig(router_kind="hybrid", router_model=tmp_path / "none.joblib"))
    assert built.router_error is not None
    assert built.gate.router is None


@pytest.mark.parametrize(
    ("flags", "code"),
    [([], 0), (["--model", "x.joblib"], 2)],
)
def test_preflight_keeps_rules_router_from_config(tmp_path, capsys, flags, code):
    cfg = tmp_path / "gate.toml"
    cfg.write_text('[router]\nkind = "rules"\n', encoding="utf-8")
    argv = ["preflight", "Przetłumacz ten list", "--config", str(cfg), *flags]
    assert main(argv) == code
    if code == 0:
        assert '"score_kind": "rule_match"' in capsys.readouterr().out


def _specialist_toml(tmp_path: Path, body: str) -> Path:
    cfg_dir = tmp_path / "conf"
    cfg_dir.mkdir(exist_ok=True)
    cfg = cfg_dir / "gate.toml"
    cfg.write_text(f"[specialists.translate]\n{body.strip()}\n", encoding="utf-8")
    return cfg


def test_config_builds_tool_hints_with_relative_catalog(tmp_path):
    cfg = _specialist_toml(
        tmp_path,
        """
kind = "tool_hints"
catalog = "tools/catalog.json"
threshold = 1
max_candidates = 2
""",
    )
    loaded = load_config(cfg)
    expected = ToolHintsSettings(
        catalog=cfg.parent.resolve() / "tools" / "catalog.json",
        selector=SelectorSettings(threshold=1.0, max_candidates=2),
    )
    assert loaded.specialists[0].settings == expected
    built = loaded.build_specialists()["translate"]
    assert isinstance(built, ToolHintsSpecialist)
    assert built.catalog_path == expected.catalog
    assert built.settings == expected.selector


def test_config_tool_hints_defaults(tmp_path):
    cfg = _specialist_toml(tmp_path, 'kind = "tool_hints"\ncatalog = "c.json"')
    built = load_config(cfg).build_specialists()["translate"]
    assert isinstance(built, ToolHintsSpecialist)
    assert built.settings == SelectorSettings(threshold=0.5, max_candidates=3)


@pytest.mark.parametrize(
    "body,match",
    [
        ('kind = "tool_hints"', "requires 'catalog'"),
        ('kind = "tool_hints"\ncatalog = ""', "nonempty string"),
        ('kind = "tool_hints"\ncatalog = "c.json"\nthreshold = "1"', "threshold"),
        ('kind = "tool_hints"\ncatalog = "c.json"\nthreshold = true', "threshold"),
        ('kind = "tool_hints"\ncatalog = "c.json"\nthreshold = 0', "threshold"),
        ('kind = "tool_hints"\ncatalog = "c.json"\nthreshold = inf', "threshold"),
        ('kind = "tool_hints"\ncatalog = "c.json"\nmax_candidates = 1.5', "max_candidates"),
        ('kind = "tool_hints"\ncatalog = "c.json"\nmax_candidates = 0', "max_candidates"),
        ('kind = "tool_hints"\ncatalog = "c.json"\nmodel = "m.pt"', "Unknown keys"),
        ('kind = "windup_language"\nmodel = "m.pt"\ncatalog = "c.json"', "Unknown keys"),
        ('kind = "windup_language"\nmodel = "m.pt"\nthreshold = 1', "Unknown keys"),
    ],
)
def test_config_rejects_invalid_tool_hints_settings(tmp_path, body, match):
    with pytest.raises(ConfigError, match=match):
        load_config(_specialist_toml(tmp_path, body))


def test_build_rejects_settings_of_another_kind(tmp_path):
    mismatched = GateConfig(
        specialists=(
            SpecialistConfig(
                label="translate",
                kind="tool_hints",
                settings=LanguageSettings(model=tmp_path / "m.pt"),
            ),
        )
    )
    with pytest.raises(ConfigError, match="requires 'catalog'"):
        mismatched.build_specialists()


def test_config_repo_context_defaults_and_overrides(tmp_path):
    from windup_gate.specialists.repo_context import RepoContextSettings, RepoContextSpecialist

    cfg = _specialist_toml(tmp_path, 'kind = "repo_context"')
    built = load_config(cfg).build_specialists()["translate"]
    assert isinstance(built, RepoContextSpecialist)
    assert built.settings == RepoContextSettings()

    custom = _specialist_toml(
        tmp_path,
        'kind = "repo_context"\n'
        "max_depth = 2\n"
        "max_files = 50\n"
        "include_git = false\n"
        "timeout_sec = 1.5",
    )
    built_custom = load_config(custom).build_specialists()["translate"]
    assert isinstance(built_custom, RepoContextSpecialist)
    assert built_custom.settings == RepoContextSettings(
        max_depth=2, max_files=50, include_git=False, timeout_sec=1.5
    )


@pytest.mark.parametrize(
    "body,match",
    [
        ('kind = "repo_context"\nmax_depth = 0', "max_depth"),
        ('kind = "repo_context"\nmax_files = true', "max_files"),
        ('kind = "repo_context"\ninclude_git = "yes"', "include_git"),
        ('kind = "repo_context"\ntimeout_sec = -1', "timeout_sec"),
        ('kind = "repo_context"\ncatalog = "c.json"', "Unknown keys"),
    ],
)
def test_config_rejects_invalid_repo_context_settings(tmp_path, body, match):
    with pytest.raises(ConfigError, match=match):
        load_config(_specialist_toml(tmp_path, body))
