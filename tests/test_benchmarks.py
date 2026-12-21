import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load_benchmark_module(name: str, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.syspath_prepend(str(ROOT / "benchmarks"))
    common_existed = "_common" in sys.modules
    path = ROOT / "benchmarks" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"benchmark_{name}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    if not common_existed:
        sys.modules.pop("_common", None)
    return module


STANDARD_ROWS = [
    SimpleNamespace(text="Przetłumacz wiadomość", label="translate"),
    SimpleNamespace(text="Streść artykuł", label="summarize"),
    SimpleNamespace(text="Jaki to język?", label="detect_language"),
    SimpleNamespace(text="Napisz test funkcji", label="code_help"),
    SimpleNamespace(text="Jaka jest pogoda?", label="other"),
]


def test_rule_metrics_skips_incompatible_taxonomy(monkeypatch):
    embedding_intent = _load_benchmark_module("embedding_intent", monkeypatch)
    rows = [
        SimpleNamespace(text="znajdź funkcję", label="code_search"),
        SimpleNamespace(text="jaki język", label="detect_language"),
        SimpleNamespace(text="inne", label="other"),
    ]
    assert embedding_intent.rule_metrics(rows) is None


def test_rule_metrics_uses_taxonomy_labels_for_compatible_data(monkeypatch):
    embedding_intent = _load_benchmark_module("embedding_intent", monkeypatch)
    metrics = embedding_intent.rule_metrics(STANDARD_ROWS)
    assert metrics == {
        "accuracy": 1.0,
        "macro_f1": 1.0,
        "non_other_count": 4,
        "non_other_coverage": 0.8,
        "non_other_accuracy": 1.0,
    }


def test_keyword_rules_report_skips_incompatible_taxonomy_without_timing(monkeypatch):
    embedding_intent = _load_benchmark_module("embedding_intent", monkeypatch)
    rows = [
        SimpleNamespace(text="znajdź funkcję", label="code_search"),
        SimpleNamespace(text="jaki język", label="detect_language"),
        SimpleNamespace(text="inne", label="other"),
    ]

    def fail_timing(*args: Any, **kwargs: Any) -> list[float]:
        raise AssertionError("rules timing must be skipped for incompatible taxonomy")

    monkeypatch.setattr(embedding_intent, "timed_rules", fail_timing)
    assert embedding_intent.keyword_rules_report(rows, repeats=1) is None


def test_keyword_rules_report_times_rules_before_computing_metrics(monkeypatch):
    embedding_intent = _load_benchmark_module("embedding_intent", monkeypatch)
    calls: list[str] = []
    original_classify = embedding_intent.classify

    def timed(rows: list[Any], repeats: int) -> list[float]:
        calls.append("timed")
        return [float(index) for index in range(len(rows) * repeats)]

    def classify(text: str) -> Any:
        calls.append("classify")
        return original_classify(text)

    monkeypatch.setattr(embedding_intent, "timed_rules", timed)
    monkeypatch.setattr(embedding_intent, "classify", classify)
    report = embedding_intent.keyword_rules_report(STANDARD_ROWS, repeats=2)
    assert calls == ["timed", *["classify"] * len(STANDARD_ROWS)]
    assert report is not None
    assert report["fit_ms"] == 0.0
    assert report["artifact_bytes"] == 0
    assert report["predict_ms"]["count"] == 10
    assert report["accuracy"] == 1.0


def test_build_report_measures_memory_after_language_benchmark(tmp_path, monkeypatch):
    benchmark_gate = _load_benchmark_module("benchmark_gate", monkeypatch)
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
