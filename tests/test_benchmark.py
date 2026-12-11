"""Tests for benchmarks/benchmark_gate.py (WG-011).

Only local, fast fixtures: a tiny runtime-trained model or stubs.
Never reads the real weights or the held-out test split.
"""

import subprocess
import sys
from pathlib import Path

import joblib
import pytest
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[1]
BENCH_DIR = ROOT / "benchmarks"
sys.path.insert(0, str(BENCH_DIR))

import benchmark_gate as bench  # noqa: E402


@pytest.fixture()
def fake_model_path(tmp_path):
    """Train a tiny 2-label model at runtime; no real weights, no test split."""
    texts = [
        "przetłumacz wiadomość na angielski",
        "przetłumacz proszę ten tekst",
        "pomóż mi z kodem w pythonie",
        "pomóż naprawić funkcję",
        "streść ten akapit w dwóch zdaniach",
        "streść proszę długi tekst",
        "jaki to język sprawdź tekst",
        "rozpoznaj język podanego zdania",
        "przypomnij mi o spotkaniu jutro",
        "co słychać u ciebie dzisiaj",
    ]
    labels = [
        "translate",
        "translate",
        "code_help",
        "code_help",
        "summarize",
        "summarize",
        "detect_language",
        "detect_language",
        "other",
        "other",
    ]
    pipeline = Pipeline(
        [
            ("tfidf", TfidfVectorizer()),
            ("classifier", LogisticRegression(max_iter=500)),
        ]
    )
    pipeline.fit(texts, labels)
    path = tmp_path / "fake-intent.joblib"
    joblib.dump(
        {
            "schema_version": 1,
            "pipeline": pipeline,
            "metadata": {
                "model_version": "fake-test-v1",
                "sklearn_version": sklearn.__version__,
            },
        },
        path,
    )
    return path


class StubIntent:
    def __init__(self):
        self.calls = []

    def predict(self, text):
        self.calls.append(text)

        class P:
            label = "translate"

        return P()


def test_percentile_basic():
    data = list(range(1, 101))
    assert bench.percentile(data, 50) == pytest.approx(50.5, abs=1.0)
    assert bench.percentile(data, 95) == pytest.approx(95.5, abs=1.0)
    with pytest.raises(ValueError):
        bench.percentile([], 50)


def test_benchmark_inputs_are_explicit_and_neutral():
    assert len(bench.BENCHMARK_INPUTS) >= 5
    for item in bench.BENCHMARK_INPUTS:
        assert item["id"] and item["text"] and len(item["text"]) > 0
        assert item["chars"] == len(item["text"])


def test_validate_rejects_bad_counts(tmp_path):
    with pytest.raises(ValueError):
        bench.validate_counts(repeats=0, warmup=0)
    with pytest.raises(ValueError):
        bench.validate_counts(repeats=5, warmup=-1)


def test_resolve_output_picks_new_when_exists(tmp_path):
    existing = tmp_path / "perf.json"
    existing.write_text("{}", encoding="utf-8")
    picked = bench.resolve_output(existing)
    assert picked != existing
    assert not picked.exists()
    # Original file untouched (no silent overwrite).
    assert existing.read_text(encoding="utf-8") == "{}"


def test_warmed_predict_excludes_warmup():
    stub = StubIntent()
    samples = bench.measure_warmed_predict(stub, ["a", "b"], repeats=10, warmup=4)
    assert len(samples) == 10
    assert len(stub.calls) == 14


def test_fake_model_loads_and_predicts(fake_model_path):
    from windup_gate.specialists.intent import IntentClassifier

    model = IntentClassifier.load(fake_model_path)
    pred = model.predict("przetłumacz wiadomość")
    assert pred.label in ("translate", "code_help")


def test_measure_load_returns_positive_samples(fake_model_path):
    samples = bench.measure_load_intent([str(fake_model_path)], repeats=3)
    assert len(samples) == 3
    assert all(s > 0 for s in samples)


def test_measure_process_startup_returns_positive_samples():
    samples = bench.measure_process_startup(sys.executable, repeats=2)
    assert len(samples) == 2
    assert all(s > 0 for s in samples)


def test_no_network_imports():
    source = (BENCH_DIR / "benchmark_gate.py").read_text(encoding="utf-8")
    for forbidden in ("socket", "urllib", "requests", "httpx", "urlopen"):
        assert forbidden not in source


def test_language_null_when_unconfigured(fake_model_path, tmp_path):
    out = tmp_path / "perf.json"
    report = bench.run_benchmark(
        model_path=fake_model_path,
        language_model=None,
        output=out,
        process_repeats=2,
        load_repeats=2,
        predict_repeats=5,
        warmup=2,
        warmed_runs=1,
    )
    assert report["language"] is None
    assert out.exists()


def test_summarize_stats_has_p50_p95():
    stats = bench.summarize([1.0, 2.0, 3.0, 4.0])
    assert stats["count"] == 4
    assert stats["p50_ms"] > 0
    assert stats["p95_ms"] >= stats["p50_ms"]


def test_benchmark_cli_help():
    proc = subprocess.run(
        [sys.executable, str(BENCH_DIR / "benchmark_gate.py"), "--help"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0
    assert "--model" in proc.stdout
