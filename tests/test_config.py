"""Tests for gate.toml configuration loading and Gate wiring."""

from pathlib import Path

import pytest

from windup_gate.config import ConfigError, GateConfig, build_gate, load_config
from windup_gate.training import train
from windup_gate.types import Request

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


def test_load_minimal_empty_toml_uses_defaults(tmp_path):
    cfg = tmp_path / "gate.toml"
    cfg.write_text("[router]\n", encoding="utf-8")
    loaded = load_config(cfg)
    assert loaded.router_model == tmp_path.resolve() / "models" / "intent.joblib"
    assert loaded.policy.min_score == 0.6
    assert loaded.specialists == ()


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
    missing_gate, err = build_gate(GateConfig(router_model=tmp_path / "missing.joblib"))
    assert err is not None
    fallback = missing_gate.analyze(Request("Przetłumacz wiadomość"))
    assert fallback.route == "fallback"
    assert fallback.reason == "intent_model_unavailable"

    model_path = tmp_path / "intent.joblib"
    train(DATA, model_path)
    gate, err = build_gate(GateConfig(router_model=model_path))
    assert err is None
    decision = gate.analyze(Request("Przetłumacz wiadomość na angielski"))
    assert decision.prediction is not None
    assert decision.prediction.label == "translate"
