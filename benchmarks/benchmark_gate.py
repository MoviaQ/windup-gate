"""Local latency/resource benchmark for WindUp Gate (WG-011).

Measures separately: Python process startup, app import, intent model load,
cold first predict, and warmed predicts (p50/p95). Local only: no network,
no LLM, no held-out test split. Benchmark inputs are fixed neutral constants.
"""

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
DEFAULT_MODEL = Path("../windup-gate/models/intent.joblib")
NOT_MEASURED = "nie zmierzono"

_RAW_INPUTS = [
    ("short-translate", "Przetłumacz proszę tę wiadomość na angielski."),
    ("short-code", "Pomóż mi naprawić błąd w funkcji sortującej listę."),
    ("short-summarize", "Streść ten akapit w dwóch zdaniach dla kolegi."),
    ("medium-detect", "Jaki to język? Sprawdź proszę poniższy krótki tekst."),
    ("medium-other", "Przypomnij mi jutro rano o spotkaniu z zespołem o dziewiątej."),
    ("long-translate", "Przetłumacz na angielski: " + "to jest zdanie testowe. " * 20),
    ("long-code", "Wyjaśnij jak działa pętla: " + "for i in range(n): " * 30),
]


def _entry(key, text):
    return {"id": key, "text": text, "chars": len(text)}


BENCHMARK_INPUTS = [_entry(k, t) for k, t in _RAW_INPUTS]
COLD_TEXT = BENCHMARK_INPUTS[0]["text"]
LANGUAGE_TEXT = "Bonjour tout le monde, comment allez-vous aujourd'hui ?"


def percentile(data, pct):
    """Nearest-rank percentile over a non-empty sample (ms values)."""
    if not data:
        raise ValueError("percentile needs a non-empty sample")
    ordered = sorted(data)
    rank = max(1, min(len(ordered), -(-pct * len(ordered) // 100)))
    return float(ordered[int(rank) - 1])


def summarize(samples):
    """p50/p95 summary (plus mean/min/max) for a list of ms samples."""
    if not samples:
        raise ValueError("summarize needs a non-empty sample")
    values = [float(v) for v in samples]
    return {
        "count": len(values),
        "p50_ms": percentile(values, 50),
        "p95_ms": percentile(values, 95),
        "mean_ms": sum(values) / len(values),
        "min_ms": min(values),
        "max_ms": max(values),
    }


def validate_counts(repeats, warmup):
    if repeats is None or repeats < 1:
        raise ValueError(f"repeats must be > 0, got {repeats}")
    if warmup is None or warmup < 0:
        raise ValueError(f"warmup must be >= 0, got {warmup}")


def resolve_output(path):
    """Return a non-existing path; never silently overwrite (adds -N suffix)."""
    candidate = Path(path)
    if not candidate.exists():
        return candidate
    stem, suffix = candidate.stem, candidate.suffix
    index = 1
    while True:
        alt = candidate.with_name(f"{stem}-{index}{suffix}")
        if not alt.exists():
            return alt
        index += 1


def _child_env():
    env = dict(os.environ)
    path = str(SRC_DIR)
    env["PYTHONPATH"] = path + os.pathsep + env.get("PYTHONPATH", "")
    return env


def measure_process_startup(python, repeats):
    """Wall time of spawning an empty Python process (interpreter startup)."""
    validate_counts(repeats, 0)
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        proc = subprocess.run([python, "-c", "pass"], capture_output=True, text=True, timeout=120)
        elapsed = (time.perf_counter() - start) * 1000
        if proc.returncode != 0:
            raise RuntimeError(f"startup probe failed: {proc.stderr.strip()}")
        samples.append(elapsed)
    return samples


def measure_import_app(python, repeats):
    """Wall time of a fresh process that only imports the application."""
    validate_counts(repeats, 0)
    code = "import windup_gate.gate, windup_gate.specialists.intent, windup_gate.cli"
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        proc = subprocess.run(
            [python, "-c", code],
            capture_output=True,
            text=True,
            timeout=180,
            env=_child_env(),
        )
        elapsed = (time.perf_counter() - start) * 1000
        if proc.returncode != 0:
            raise RuntimeError(f"import probe failed: {proc.stderr.strip()}")
        samples.append(elapsed)
    return samples


def measure_load_intent(model_paths, repeats):
    """In-process repeated IntentClassifier.load timings (ms each)."""
    validate_counts(repeats, 0)
    sys.path.insert(0, str(SRC_DIR))
    from windup_gate.specialists.intent import IntentClassifier

    samples = []
    for index in range(repeats):
        path = Path(model_paths[index % len(model_paths)])
        start = time.perf_counter()
        IntentClassifier.load(path)
        samples.append((time.perf_counter() - start) * 1000)
    return samples


_COLD_CHILD = (
    "import sys, time; "
    "sys.path.insert(0, sys.argv[1]); "
    "from pathlib import Path; "
    "from windup_gate.specialists.intent import IntentClassifier; "
    "m = IntentClassifier.load(Path(sys.argv[2])); "
    "t0 = time.perf_counter(); m.predict(sys.argv[3]); "
    "print(f'{(time.perf_counter() - t0) * 1000:.3f}')"
)


def measure_cold_first_predict(python, model_path, repeats):
    """First predict in a fresh process per repetition (child times predict)."""
    validate_counts(repeats, 0)
    samples = []
    for _ in range(repeats):
        proc = subprocess.run(
            [python, "-c", _COLD_CHILD, str(SRC_DIR), str(model_path), COLD_TEXT],
            capture_output=True,
            text=True,
            timeout=300,
            env=_child_env(),
        )
        if proc.returncode != 0:
            raise RuntimeError(f"cold predict probe failed: {proc.stderr.strip()}")
        samples.append(float(proc.stdout.strip()))
    return samples


def measure_warmed_predict(model, texts, repeats, warmup):
    """Per-predict timings after `warmup` discarded predictions."""
    validate_counts(repeats, warmup)
    for index in range(warmup):
        model.predict(texts[index % len(texts)])
    samples = []
    for index in range(repeats):
        text = texts[(index + warmup) % len(texts)]
        start = time.perf_counter()
        model.predict(text)
        samples.append((time.perf_counter() - start) * 1000)
    return samples


def read_rss_kb():
    """Current process RSS in KiB via /proc (None when unavailable)."""
    try:
        with open("/proc/self/status", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1])
    except (OSError, ValueError, IndexError):
        return None
    return None


def read_peak_kb():
    """Peak process RSS in KiB via resource (None when unavailable)."""
    try:
        import resource

        return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except (ImportError, OSError, ValueError):
        return None


def collect_environment(model_path, language_model):
    try:
        import joblib
        import sklearn

        sklearn_version = sklearn.__version__
        joblib_version = joblib.__version__
    except ImportError:
        sklearn_version = joblib_version = "unknown"
    try:
        affinity = len(os.sched_affinity(0))
    except (AttributeError, OSError):
        affinity = os.cpu_count()
    try:
        with open("/proc/meminfo", encoding="utf-8") as handle:
            mem_total = next(
                (line.strip() for line in handle if line.startswith("MemTotal:")), "unknown"
            )
    except OSError:
        mem_total = "unknown"
    disk = shutil.disk_usage(Path.cwd())
    model_size = Path(model_path).stat().st_size if Path(model_path).is_file() else None
    lang_size = None
    if language_model and Path(language_model).is_file():
        lang_size = Path(language_model).stat().st_size
    return {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "system": platform.platform(),
        "sklearn_version": sklearn_version,
        "joblib_version": joblib_version,
        "cpu_count": os.cpu_count(),
        "affinity_threads": affinity,
        "mem_total": mem_total,
        "disk_free_bytes": disk.free,
        "model_path": str(model_path),
        "model_size_bytes": model_size,
        "language_model_path": str(language_model) if language_model else None,
        "language_model_size_bytes": lang_size,
        "method": "time.perf_counter, subprocess wall time, /proc+resource RSS, stdlib only",
    }


def measure_language(python, language_model, repeats, warmup):
    """Cold (fresh process) vs warm language-detector timings, or None."""
    if not language_model:
        return None
    sys.path.insert(0, str(SRC_DIR))
    from windup_gate.specialists.language import (
        LanguageModelError,
        WindupLanguageSpecialist,
    )

    try:
        cold_code = (
            "import sys, time; "
            "sys.path.insert(0, sys.argv[1]); "
            "from pathlib import Path; "
            "from windup_gate.specialists.language import WindupLanguageSpecialist; "
            "s = WindupLanguageSpecialist(Path(sys.argv[2])); "
            "t0 = time.perf_counter(); s.predict(sys.argv[3]); "
            "print(f'{(time.perf_counter() - t0) * 1000:.3f}')"
        )
        cold = []
        for _ in range(repeats):
            proc = subprocess.run(
                [python, "-c", cold_code, str(SRC_DIR), str(language_model), LANGUAGE_TEXT],
                capture_output=True,
                text=True,
                timeout=300,
                env=_child_env(),
            )
            if proc.returncode != 0:
                raise LanguageModelError(proc.stderr.strip() or "cold probe failed")
            cold.append(float(proc.stdout.strip()))
        specialist = WindupLanguageSpecialist(Path(language_model))
        warm = measure_warmed_predict(specialist, [LANGUAGE_TEXT], repeats, warmup)
        return {"cold_first_ms": summarize(cold), "warmed_ms": summarize(warm)}
    except Exception as exc:  # noqa: BLE001 - reported explicitly, never silent
        print(f"language benchmark unavailable: {exc}", file=sys.stderr)
        return {
            "configured": str(language_model),
            "error": str(exc),
            "cold_first_ms": None,
            "warmed_ms": None,
        }


def run_benchmark(
    model_path,
    language_model,
    output,
    process_repeats,
    load_repeats,
    predict_repeats,
    warmup,
    warmed_runs,
):
    validate_counts(process_repeats, 0)
    validate_counts(load_repeats, 0)
    validate_counts(predict_repeats, warmup)
    validate_counts(warmed_runs, 0)
    model_path = Path(model_path)
    if not model_path.is_file():
        raise ValueError(f"intent model not found: {model_path}")
    if language_model is not None and not Path(language_model).is_file():
        raise ValueError(f"language model not found: {language_model}")
    python = sys.executable
    rss_baseline = read_rss_kb()

    process_ms = summarize(measure_process_startup(python, process_repeats))
    import_ms = summarize(measure_import_app(python, process_repeats))
    load_ms = summarize(measure_load_intent([str(model_path)], load_repeats))
    cold_ms = summarize(measure_cold_first_predict(python, model_path, load_repeats))
    rss_after_load = read_rss_kb()

    sys.path.insert(0, str(SRC_DIR))
    from windup_gate.specialists.intent import IntentClassifier

    warmed_runs_out = []
    for _ in range(warmed_runs):
        model = IntentClassifier.load(model_path)
        texts = [item["text"] for item in BENCHMARK_INPUTS]
        samples = measure_warmed_predict(model, texts, predict_repeats, warmup)
        warmed_runs_out.append(summarize(samples))
    rss_peak = read_peak_kb()
    language = measure_language(python, language_model, load_repeats, warmup)

    report = {
        "config": {
            "model": str(model_path),
            "language_model": str(language_model) if language_model else NOT_MEASURED,
            "process_repeats": process_repeats,
            "load_repeats": load_repeats,
            "predict_repeats": predict_repeats,
            "warmup": warmup,
            "warmed_runs": warmed_runs,
            "network": "none (local only, no LLM)",
        },
        "inputs": BENCHMARK_INPUTS,
        "input_lengths": {i["id"]: i["chars"] for i in BENCHMARK_INPUTS},
        "process_startup_ms": process_ms,
        "import_app_ms": import_ms,
        "load_intent_ms": load_ms,
        "cold_first_predict_ms": cold_ms,
        "warmed_predict_ms": warmed_runs_out,
        "memory": {
            "note": (
                "Process RSS only; not exact model memory. "
                "Peak from resource.getrusage, current from /proc/self/status."
            ),
            "rss_baseline_kb": rss_baseline,
            "rss_after_load_kb": rss_after_load,
            "rss_peak_kb": rss_peak,
        },
        "environment": collect_environment(model_path, language_model),
        "language": language,
    }
    target = resolve_output(Path(output))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report["_output"] = str(target)
    return report


def build_parser():
    parser = argparse.ArgumentParser(description="Local WindUp Gate benchmark (no network).")
    parser.add_argument(
        "--model", type=Path, default=DEFAULT_MODEL, help="Trusted local intent joblib artifact"
    )
    parser.add_argument(
        "--language-model",
        type=Path,
        default=None,
        help="Optional trusted language weights; unset means not measured",
    )
    parser.add_argument("--output", type=Path, default=Path("reports/performance.json"))
    parser.add_argument("--process-repeats", type=int, default=30)
    parser.add_argument("--load-repeats", type=int, default=30)
    parser.add_argument("--predict-repeats", type=int, default=200)
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--warmed-runs", type=int, default=3)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        report = run_benchmark(
            model_path=args.model,
            language_model=args.language_model,
            output=args.output,
            process_repeats=args.process_repeats,
            load_repeats=args.load_repeats,
            predict_repeats=args.predict_repeats,
            warmup=args.warmup,
            warmed_runs=args.warmed_runs,
        )
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(
        json.dumps(
            {
                "output": report["_output"],
                "process_startup_ms": report["process_startup_ms"],
                "import_app_ms": report["import_app_ms"],
                "load_intent_ms": report["load_intent_ms"],
                "cold_first_predict_ms": report["cold_first_predict_ms"],
                "warmed_predict_ms": report["warmed_predict_ms"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
