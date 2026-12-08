"""Local, network-free benchmark for the WindUp Gate intent path.

Run from the repository root:

    .venv/bin/python benchmarks/benchmark_gate.py --repeats 1000 \
        --output reports/performance.json

The language detector is optional. Pass both --language-source and
--language-weights to measure its cold and warm calls; without them the report
says "not measured" instead of inventing a result.
"""

import argparse
import json
import math
import os
import platform
import resource
import statistics
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import sklearn

from windup_gate.policy import Policy
from windup_gate.specialists.intent import IntentClassifier

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK_TEXTS = (
    "Przetłumacz wiadomość na angielski",
    "Streść ten artykuł w trzech zdaniach",
    "Jaki to język?",
    "Napisz test jednostkowy dla tej funkcji",
    "Zrób to samo co wcześniej",
    "qxzvjk 987654321",
    "Przygotuj krótkie podsumowanie maila z ostatniego tygodnia",
    "Wyjaśnij, dlaczego ten kod w Pythonie zwraca wyjątek przy pustej liście",
)
LANGUAGE_TEXT = "To jest przykładowe zdanie po polsku. Nie mogę się zalogować."


def percentile(values: list[float], percent: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, math.ceil(percent / 100 * len(ordered)) - 1))
    return ordered[index]


def summary_ms(values: list[float]) -> dict[str, float]:
    return {
        "count": len(values),
        "min": min(values),
        "p50": percentile(values, 50),
        "p95": percentile(values, 95),
        "max": max(values),
        "mean": statistics.fmean(values),
    }


def timed(call: Callable[[], Any], repeats: int) -> list[float]:
    values: list[float] = []
    for _ in range(repeats):
        start = time.perf_counter()
        call()
        values.append((time.perf_counter() - start) * 1000)
    return values


def process_startup_ms(repeats: int) -> list[float]:
    values: list[float] = []
    for _ in range(repeats):
        start = time.perf_counter()
        result = subprocess.run(
            [sys.executable, "-c", "import windup_gate"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        values.append((time.perf_counter() - start) * 1000)
        if result.returncode != 0:
            raise RuntimeError(f"startup probe failed: {result.stderr}")
    return values


def memory_mb() -> float:
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOS reports bytes; Linux reports KiB.
    return usage / (1024 * 1024) if platform.system() == "Darwin" else usage / 1024


def language_measurements(source: str | None, weights: str | None, repeats: int) -> dict[str, Any]:
    if not source or not weights:
        return {
            "measured": False,
            "reason": "pass --language-source and --language-weights to measure; "
            "no numbers invented",
        }
    sys.path.insert(0, str(Path(source).resolve()))
    try:
        from windup_gate.specialists.language import WindupLanguageSpecialist

        specialist = WindupLanguageSpecialist(Path(weights))
        start = time.perf_counter()
        first = specialist.predict(LANGUAGE_TEXT)
        cold_ms = (time.perf_counter() - start) * 1000
        warm_ms = timed(lambda: specialist.predict(LANGUAGE_TEXT), repeats)
        return {
            "measured": True,
            "cold_first_call_ms": cold_ms,
            "warm_ms": summary_ms(warm_ms),
            "model_version": first.model_version,
            "score_kind": first.score_kind,
            "language": first.language,
            "source": source,
            "weights": weights,
            "weights_bytes": Path(weights).stat().st_size,
        }
    finally:
        sys.path.pop(0)


def build_report(
    *,
    model_path: Path,
    repeats: int,
    startup_repeats: int,
    load_repeats: int,
    language_source: str | None,
    language_weights: str | None,
    language_repeats: int,
) -> dict[str, Any]:
    if not model_path.exists():
        raise FileNotFoundError(f"Model not found: {model_path}")
    startup = process_startup_ms(startup_repeats)
    load_times = timed(lambda: IntentClassifier.load(model_path), load_repeats)
    model = IntentClassifier.load(model_path)
    for text in BENCHMARK_TEXTS:
        model.predict(text)
    texts = [BENCHMARK_TEXTS[index % len(BENCHMARK_TEXTS)] for index in range(repeats)]
    # A plain loop keeps the measured unit obvious: one predict() call.
    prediction_times = []
    for text in texts:
        start = time.perf_counter()
        model.predict(text)
        prediction_times.append((time.perf_counter() - start) * 1000)
    return {
        "scope": "local intent path; not an LLM cost comparison",
        "model_version": model.metadata.get("model_version"),
        "model_path": str(model_path),
        "model_bytes": model_path.stat().st_size,
        "policy": {"min_score": Policy().min_score, "min_margin": Policy().min_margin},
        "method": {
            "timer": "time.perf_counter",
            "clock": "monotonic",
            "process_startup": "new Python process importing windup_gate",
            "model_load": f"{load_repeats} loads of the same artifact; OS cache warm",
            "intent_prediction": f"{repeats} calls after warm-up; one call per measurement",
            "language_cold": "first predict includes lazy source import and weight load",
            "warmup": "one predict per benchmark text before intent timings",
            "percentile": "nearest-rank on sorted samples",
        },
        "environment": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "cpu_count": os.cpu_count(),
            "python": platform.python_version(),
            "scikit_learn": sklearn.__version__,
            "pid": os.getpid(),
        },
        "inputs": [
            {"id": index, "chars": len(text), "text": text}
            for index, text in enumerate(BENCHMARK_TEXTS)
        ],
        "measurements_ms": {
            "process_startup": summary_ms(startup),
            "model_load": summary_ms(load_times),
            "intent_prediction": summary_ms(prediction_times),
        },
        "memory": {
            "rss_peak_mb_after_benchmark": memory_mb(),
        },
        "language": language_measurements(language_source, language_weights, language_repeats),
        "notes": [
            "All text inputs are explicit local constants; the final test split is not used.",
            "Filesystem and CPU state affect timings; rerun on the target machine.",
            "No network is used by this script.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=ROOT / "models" / "intent.joblib")
    parser.add_argument("--repeats", type=int, default=1000)
    parser.add_argument("--startup-repeats", type=int, default=15)
    parser.add_argument("--load-repeats", type=int, default=15)
    parser.add_argument("--language-repeats", type=int, default=50)
    parser.add_argument("--language-source")
    parser.add_argument("--language-weights")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    for name in ("repeats", "startup_repeats", "load_repeats", "language_repeats"):
        if getattr(args, name) < 1:
            parser.error(f"--{name.replace('_', '-')} must be at least 1")
    report = build_report(
        model_path=args.model,
        repeats=args.repeats,
        startup_repeats=args.startup_repeats,
        load_repeats=args.load_repeats,
        language_source=args.language_source,
        language_weights=args.language_weights,
        language_repeats=args.language_repeats,
    )
    text = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
