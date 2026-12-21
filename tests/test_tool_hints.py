"""Tests for the tool_hints enrich specialist through Gate and the CLI."""

import json
from pathlib import Path

import pytest

from windup_gate.cli import format_context_block, main
from windup_gate.gate import Gate
from windup_gate.policy import Policy
from windup_gate.specialists.base import SpecialistRuntimeError
from windup_gate.specialists.tool_hints import ToolHintsSpecialist
from windup_gate.tools import SelectorSettings
from windup_gate.training import train
from windup_gate.types import Prediction, Request

ROOT = Path(__file__).resolve().parents[1]
DEMO_DATA = ROOT / "data" / "demo"
SHIPPED_CATALOG = ROOT / "data" / "tool_catalog" / "catalog.json"

CATALOG = {
    "version": "test-catalog",
    "tools": [
        {
            "id": "translate_text",
            "name": "Tłumaczenie tekstu",
            "description": "Przetłumaczenie tekstu z jednego języka na inny.",
            "keywords": ["przetłumacz*", "tłumacz*"],
        },
        {
            "id": "summarize_text",
            "name": "Streszczenie",
            "description": "Skrót najważniejszych punktów.",
            "keywords": ["streść", "podsumuj*"],
        },
    ],
}


def _write_catalog(path: Path) -> Path:
    path.write_text(json.dumps(CATALOG, ensure_ascii=False), encoding="utf-8")
    return path


class _StubRouter:
    labels: tuple[str, ...] = ("translate", "other")
    model_version = "stub-router"

    def predict(self, text: str) -> Prediction:
        return Prediction("translate", 0.9, 0.5, "stub-router", {"translate": 0.9})


def test_specialist_returns_tool_hint_context_for_matching_request(tmp_path):
    specialist = ToolHintsSpecialist(_write_catalog(tmp_path / "catalog.json"))
    outcome = specialist.run(Request("Przetłumacz ten mail na angielski"))

    assert outcome.accepted is True
    assert outcome.mode == "enrich"
    assert outcome.specialist == "tool_hints"
    assert outcome.reason == "matched_keywords"
    assert outcome.model_version.startswith("tool-catalog-sha256-")
    assert outcome.payload == {}
    assert len(outcome.context) == 1
    item = outcome.context[0]
    assert item.kind == "tool_hint"
    assert item.source == "tool_hints"
    assert item.path is None
    assert item.score == 1.0
    assert item.content.startswith("translate_text (Tłumaczenie tekstu):")


def test_specialist_abstains_explicitly_without_a_match(tmp_path):
    specialist = ToolHintsSpecialist(_write_catalog(tmp_path / "catalog.json"))
    outcome = specialist.run(Request("Translate this email into English"))

    assert outcome.accepted is False
    assert outcome.reason == "no_matching_tool"
    assert outcome.context == ()


def test_specialist_loads_catalog_lazily_and_once(tmp_path):
    catalog = tmp_path / "catalog.json"
    specialist = ToolHintsSpecialist(catalog)  # missing file is fine until run()
    _write_catalog(catalog)
    first = specialist.run(Request("Streść raport"))
    catalog.unlink()
    second = specialist.run(Request("Streść raport"))
    assert second.accepted is True
    assert second.context == first.context
    assert second.model_version == first.model_version


@pytest.mark.parametrize(
    "content",
    [None, b"{not json", json.dumps({"tools": []}).encode(), b"\xff\xfe"],
)
def test_specialist_maps_catalog_errors_to_runtime_error(tmp_path, content):
    catalog = tmp_path / "catalog.json"
    if content is not None:
        catalog.write_bytes(content)
    specialist = ToolHintsSpecialist(catalog)
    with pytest.raises(SpecialistRuntimeError, match="Cannot load tool catalog"):
        specialist.run(Request("Przetłumacz"))


def test_specialist_respects_threshold_and_max_candidates(tmp_path):
    catalog = _write_catalog(tmp_path / "catalog.json")
    text = "Przetłumacz i podsumuj"
    both = ToolHintsSpecialist(catalog).run(Request(text))
    assert [item.content.split(" ")[0] for item in both.context] == [
        "summarize_text",
        "translate_text",
    ]
    one = ToolHintsSpecialist(catalog, SelectorSettings(max_candidates=1)).run(Request(text))
    assert len(one.context) == 1
    strict = ToolHintsSpecialist(catalog, SelectorSettings(threshold=2.0)).run(Request(text))
    assert strict.accepted is False
    assert strict.reason == "no_matching_tool"


def test_shipped_catalog_works_with_specialist():
    outcome = ToolHintsSpecialist(SHIPPED_CATALOG).run(Request("Przetłumacz ten mail"))
    assert outcome.accepted is True
    assert outcome.context[0].content.startswith("translate_text ")


def test_gate_enrich_route_with_context_block_and_fallbacks(tmp_path):
    catalog = _write_catalog(tmp_path / "catalog.json")
    gate = Gate(_StubRouter(), specialists={"translate": ToolHintsSpecialist(catalog)})

    enriched = gate.analyze(Request("Przetłumacz wiadomość"))
    assert enriched.route == "enrich"
    assert enriched.completed is False
    assert enriched.handler == "tool_hints"
    block = format_context_block(enriched)
    assert "(tool_hint, source=tool_hints, score=1.000)" in block
    assert "translate_text (Tłumaczenie tekstu):" in block

    no_match = gate.analyze(Request("Translate the message"))
    assert no_match.route == "fallback"
    assert no_match.reason == "no_matching_tool"

    tight = Gate(
        _StubRouter(),
        Policy(max_context_chars=20),
        specialists={"translate": ToolHintsSpecialist(catalog)},
    )
    over_budget = tight.analyze(Request("Przetłumacz wiadomość"))
    assert over_budget.route == "fallback"
    assert over_budget.reason == "context_budget_exceeded"
    assert over_budget.context == ()

    broken = Gate(
        _StubRouter(),
        specialists={"translate": ToolHintsSpecialist(tmp_path / "missing.json")},
    )
    unavailable = broken.analyze(Request("Przetłumacz wiadomość"))
    assert unavailable.route == "fallback"
    assert unavailable.reason == "specialist_unavailable"
    assert unavailable.error is not None and "Cannot load tool catalog" in unavailable.error


@pytest.fixture
def router_model(tmp_path: Path) -> Path:
    output = tmp_path / "intent.joblib"
    train(DEMO_DATA, output)
    return output


def _preflight_cli(text: str, cfg: Path, capsys: pytest.CaptureFixture[str]) -> dict:
    assert main(["preflight", text, "--config", str(cfg), "--include-context-block"]) == 0
    return json.loads(capsys.readouterr().out)


def test_cli_preflight_with_tool_hints_config(router_model, tmp_path, capsys):
    catalog = _write_catalog(tmp_path / "catalog.json")
    base = f"""
[router]
model = "{router_model.as_posix()}"

[policy]
min_score = 0.4
min_margin = 0.05
{{extra_policy}}

[specialists.translate]
kind = "tool_hints"
catalog = "{catalog.as_posix()}"
"""
    cfg = tmp_path / "gate.toml"
    cfg.write_text(base.replace("{extra_policy}", ""), encoding="utf-8")
    matched = _preflight_cli("Przetłumacz wiadomość na angielski", cfg, capsys)
    assert matched["route"] == "enrich"
    assert matched["completed"] is False
    assert matched["context"][0]["kind"] == "tool_hint"
    assert "translate_text (Tłumaczenie tekstu):" in matched["context_block"]

    no_match = _preflight_cli("Wiadomość na angielski proszę", cfg, capsys)
    assert no_match["prediction"]["label"] == "translate"
    assert no_match["route"] == "fallback"
    assert no_match["reason"] == "no_matching_tool"

    tight_cfg = tmp_path / "tight.toml"
    tight_cfg.write_text(base.replace("{extra_policy}", "max_context_chars = 10"), "utf-8")
    over = _preflight_cli("Przetłumacz wiadomość na angielski", tight_cfg, capsys)
    assert over["route"] == "fallback"
    assert over["reason"] == "context_budget_exceeded"
    assert over["context_block"] is None
