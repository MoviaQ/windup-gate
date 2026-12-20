"""Tests for the tool_hints enrich specialist, its config, budget and daemon path."""

import json
import socket
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from windup_gate.cli import format_context_block, main
from windup_gate.config import BuiltGate, ConfigError, load_config
from windup_gate.gate import Gate
from windup_gate.policy import Policy, context_item_chars
from windup_gate.server import GateHTTPServer, create_server, preflight_via_daemon
from windup_gate.specialists.base import SpecialistRuntimeError
from windup_gate.specialists.tool_hints import ToolHintsSpecialist
from windup_gate.training import train
from windup_gate.types import ContextItem, Prediction, Request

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


def _write_catalog(path: Path, payload: object = CATALOG) -> Path:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


class _StubRouter:
    labels: tuple[str, ...] = ("translate", "other")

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


@pytest.mark.parametrize(
    "kwargs,match",
    [
        ({"threshold": 0.0}, "threshold"),
        ({"threshold": float("nan")}, "threshold"),
        ({"threshold": True}, "threshold"),
        ({"max_candidates": 0}, "max_candidates"),
        ({"max_candidates": True}, "max_candidates"),
    ],
)
def test_specialist_rejects_invalid_parameters(tmp_path, kwargs, match):
    with pytest.raises(ValueError, match=match):
        ToolHintsSpecialist(tmp_path / "catalog.json", **kwargs)


def test_specialist_respects_threshold_and_max_candidates(tmp_path):
    catalog = _write_catalog(tmp_path / "catalog.json")
    text = "Przetłumacz i podsumuj"
    both = ToolHintsSpecialist(catalog).run(Request(text))
    assert [item.content.split(" ")[0] for item in both.context] == [
        "summarize_text",
        "translate_text",
    ]
    one = ToolHintsSpecialist(catalog, max_candidates=1).run(Request(text))
    assert len(one.context) == 1
    strict = ToolHintsSpecialist(catalog, threshold=2.0).run(Request(text))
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


def test_context_budget_counts_source_and_path_not_only_content():
    long_path = ContextItem(kind="file_path", source="grep", path="a/" * 30 + "x.py")
    assert context_item_chars(long_path) == len("grep") + len(long_path.path or "")
    policy = Policy(max_context_chars=50)
    assert policy.context_rejection_reason((long_path,)) == "context_budget_exceeded"

    short = ContextItem(kind="note", source="s", content="x" * 49)
    assert policy.context_rejection_reason((short,)) is None
    one_over = ContextItem(kind="note", source="ss", content="x" * 49)
    assert policy.context_rejection_reason((one_over,)) == "context_budget_exceeded"


def _toml(tmp_path: Path, body: str) -> Path:
    cfg_dir = tmp_path / "conf"
    cfg_dir.mkdir(exist_ok=True)
    cfg = cfg_dir / "gate.toml"
    cfg.write_text(body.strip(), encoding="utf-8")
    return cfg


def test_config_builds_tool_hints_with_relative_catalog(tmp_path):
    cfg = _toml(
        tmp_path,
        """
[specialists.translate]
kind = "tool_hints"
catalog = "tools/catalog.json"
threshold = 1
max_candidates = 2
""",
    )
    loaded = load_config(cfg)
    spec = loaded.specialists[0]
    assert spec.catalog == cfg.parent.resolve() / "tools" / "catalog.json"
    assert spec.threshold == 1.0
    assert spec.max_candidates == 2
    built = loaded.build_specialists()["translate"]
    assert isinstance(built, ToolHintsSpecialist)
    assert built.catalog_path == spec.catalog
    assert built.threshold == 1.0
    assert built.max_candidates == 2


def test_config_tool_hints_defaults(tmp_path):
    cfg = _toml(tmp_path, '[specialists.translate]\nkind = "tool_hints"\ncatalog = "c.json"\n')
    built = load_config(cfg).build_specialists()["translate"]
    assert isinstance(built, ToolHintsSpecialist)
    assert built.threshold == 0.5
    assert built.max_candidates == 3


@pytest.mark.parametrize(
    "body,match",
    [
        ('kind = "tool_hints"', "requires 'catalog'"),
        ('kind = "tool_hints"\ncatalog = ""', "nonempty string"),
        ('kind = "tool_hints"\ncatalog = "c.json"\nthreshold = "1"', "must be a number"),
        ('kind = "tool_hints"\ncatalog = "c.json"\nthreshold = true', "must be a number"),
        ('kind = "tool_hints"\ncatalog = "c.json"\nthreshold = 0', "threshold"),
        ('kind = "tool_hints"\ncatalog = "c.json"\nthreshold = inf', "threshold"),
        ('kind = "tool_hints"\ncatalog = "c.json"\nmax_candidates = 1.5', "must be an integer"),
        ('kind = "tool_hints"\ncatalog = "c.json"\nmax_candidates = 0', "max_candidates"),
        ('kind = "tool_hints"\ncatalog = "c.json"\nmodel = "m.pt"', "Unknown keys"),
        ('kind = "windup_language"\nmodel = "m.pt"\ncatalog = "c.json"', "Unknown keys"),
        ('kind = "windup_language"\nmodel = "m.pt"\nthreshold = 1', "Unknown keys"),
    ],
)
def test_config_rejects_invalid_tool_hints_settings(tmp_path, body, match):
    cfg = _toml(tmp_path, f"[specialists.translate]\n{body}\n")
    with pytest.raises(ConfigError, match=match):
        load_config(cfg)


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
    cfg = _toml(tmp_path, base.replace("{extra_policy}", ""))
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


@contextmanager
def _daemon(built: BuiltGate) -> Iterator[str]:
    server = create_server(built, host="127.0.0.1", port=0)
    assert isinstance(server, GateHTTPServer)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02})
    thread.daemon = True
    thread.start()
    try:
        host, port = server.server_address[:2]
        yield f"http://{host}:{port}"
    finally:
        server.shutdown()
        thread.join(timeout=3.0)
        server.server_close()


def test_daemon_preflight_returns_tool_hint_context(tmp_path, monkeypatch):
    catalog = _write_catalog(tmp_path / "catalog.json")
    gate = Gate(_StubRouter(), specialists={"translate": ToolHintsSpecialist(catalog)})

    real_connect = socket.socket.connect
    targets: list[Any] = []

    def recording_connect(self: socket.socket, address: Any) -> None:
        targets.append(address)
        real_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", recording_connect)
    with _daemon(BuiltGate(gate=gate)) as url:
        enriched = preflight_via_daemon(Request("Przetłumacz wiadomość"), url=url)
        no_match = preflight_via_daemon(Request("Translate the message"), url=url)

    assert enriched.route == "enrich"
    assert enriched.completed is False
    assert enriched.context[0].kind == "tool_hint"
    assert "translate_text (Tłumaczenie tekstu):" in format_context_block(enriched)
    assert no_match.route == "fallback"
    assert no_match.reason == "no_matching_tool"
    assert targets
    assert all(isinstance(address, tuple) and address[0] == "127.0.0.1" for address in targets)
