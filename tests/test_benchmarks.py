import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def _load_benchmark_module(name: str) -> Any:
    common_path = ROOT / "benchmarks" / "_common.py"
    if "_common" not in sys.modules:
        common_spec = importlib.util.spec_from_file_location("_common", common_path)
        assert common_spec is not None and common_spec.loader is not None
        common_module = importlib.util.module_from_spec(common_spec)
        sys.modules["_common"] = common_module
        common_spec.loader.exec_module(common_module)
    path = ROOT / "benchmarks" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"benchmark_{name}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    return module


def test_rule_metrics_skips_incompatible_taxonomy():
    embedding_intent = _load_benchmark_module("embedding_intent")
    rows = [
        SimpleNamespace(text="znajdź funkcję", label="code_search"),
        SimpleNamespace(text="jaki język", label="detect_language"),
        SimpleNamespace(text="inne", label="other"),
    ]
    assert embedding_intent.rule_metrics(rows) is None


def test_rule_metrics_uses_taxonomy_labels_for_compatible_data():
    embedding_intent = _load_benchmark_module("embedding_intent")
    rows = [
        SimpleNamespace(text="Przetłumacz wiadomość", label="translate"),
        SimpleNamespace(text="Streść artykuł", label="summarize"),
        SimpleNamespace(text="Jaki to język?", label="detect_language"),
        SimpleNamespace(text="Napisz test funkcji", label="code_help"),
        SimpleNamespace(text="Jaka jest pogoda?", label="other"),
    ]
    metrics = embedding_intent.rule_metrics(rows)
    assert metrics is not None
    assert 0.0 <= metrics["accuracy"] <= 1.0
    assert 0.0 <= metrics["macro_f1"] <= 1.0
    assert 0.0 <= metrics["non_other_coverage"] <= 1.0
    assert metrics["non_other_accuracy"] is not None


def test_build_report_measures_memory_after_language_benchmark(tmp_path, monkeypatch):
    benchmark_gate = _load_benchmark_module("benchmark_gate")
    from windup_gate.training import train

    model_path = tmp_path / "intent.joblib"
    train(ROOT / "data" / "demo", model_path)
    calls: list[str] = []
    language = {"measured": False}

    monkeypatch.setattr(benchmark_gate, "process_startup_ms", lambda repeats: [1.0])
    monkeypatch.setattr(
        benchmark_gate,
        "language_measurements",
        lambda *args: calls.append("language") or language,
    )
    monkeypatch.setattr(benchmark_gate, "memory_mb", lambda: calls.append("memory") or 42.0)
    report = benchmark_gate.build_report(
        model_path=model_path,
        repeats=1,
        startup_repeats=1,
        load_repeats=1,
        language_source=str(tmp_path / "source"),
        language_weights=str(tmp_path / "weights"),
        language_repeats=1,
    )
    assert calls == ["language", "memory"]
    assert report["language"] == language
    assert report["memory"]["rss_peak_mb_after_benchmark"] == 42.0
