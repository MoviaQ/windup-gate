"""Reusable CI checks for frozen datasets and validation regression gates.

Run from the repository root with:
    uv run --no-sync python scripts/ci_checks.py [datasets|regression|all]

Held-out test splits are only inspected structurally by ``load_splits()`` and
checksum checks; model evaluation always uses ``split="validation"``.
"""

import argparse
import hashlib
import importlib.util
import json
import math
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from windup_gate.data import fingerprint, load_splits
from windup_gate.evaluation import evaluate
from windup_gate.training import train_calibrated

REPO_ROOT = Path(__file__).resolve().parents[1]
CURATED_FILES = ("train.jsonl", "validation.jsonl", "test.jsonl", "manifest.json")
CURATED_SPLITS = ("train", "validation", "test")

# Calibration protocol from WG-010 (reports/calibration-validation.md):
# train_calibrated(data/curated, seed=42, folds=5) scored 0.84 accuracy on
# validation; with default Policy thresholds (0.6 / 0.15) that yields
# macro_f1=0.8291, coverage=0.6800, accepted_accuracy=0.9118.
# Floors leave headroom for minor numerical/library drift (~0.05-0.13) while
# catching silent regressions in vectorization, calibration, policy, or metrics.
CURATED_SEED = 42
CURATED_FOLDS = 5
MIN_CURATED_MACRO_F1 = 0.78
MIN_CURATED_COVERAGE = 0.55
MIN_CURATED_ACCEPTED_ACCURACY = 0.85


def _load_curated_builder(build_script: Path) -> Any:
    spec = importlib.util.spec_from_file_location("windup_curated_build", build_script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load curated dataset builder from {build_script}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    return module


def verify_datasets(root: Path = REPO_ROOT) -> dict[str, dict[str, int]]:
    """Validate demo/curated splits, manifest hashes, and reproducible rebuild."""
    summary: dict[str, dict[str, int]] = {}
    for rel in ("data/demo", "data/curated"):
        splits = load_splits(root / rel)
        summary[rel] = {split: len(rows) for split, rows in splits.items()}

    curated = root / "data" / "curated"
    manifest = json.loads((curated / "manifest.json").read_text(encoding="utf-8"))
    curated_splits = load_splits(curated)
    for split in CURATED_SPLITS:
        raw = (curated / f"{split}.jsonl").read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        fp = fingerprint(curated_splits[split])
        if sha != manifest["file_sha256"][split]:
            raise ValueError(f"SHA-256 mismatch for data/curated/{split}.jsonl")
        if fp != manifest["fingerprints"][split]:
            raise ValueError(f"Fingerprint mismatch for data/curated/{split}.jsonl")

    builder = _load_curated_builder(curated / "build.py")
    with tempfile.TemporaryDirectory() as tmp:
        rebuilt = Path(tmp)
        builder.build_dataset(rebuilt)
        for filename in CURATED_FILES:
            expected = (curated / filename).read_bytes()
            actual = (rebuilt / filename).read_bytes()
            if actual != expected:
                raise ValueError(
                    f"data/curated/{filename} differs from deterministic build.py output"
                )
    return summary


def _finite_metric(name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name}={value!r} must be a finite number")
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name}={value!r} must be a finite number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name}={value!r} must be a finite number")
    return number


def check_regression_thresholds(
    report: dict[str, Any],
    *,
    min_macro_f1: float = MIN_CURATED_MACRO_F1,
    min_coverage: float = MIN_CURATED_COVERAGE,
    min_accepted_accuracy: float = MIN_CURATED_ACCEPTED_ACCURACY,
) -> dict[str, float]:
    """Assert that a validation evaluation report meets regression floors."""
    if report.get("split") != "validation":
        raise ValueError(
            f"Regression gate must evaluate split='validation', got {report.get('split')!r}"
        )
    macro_f1 = _finite_metric("macro_f1", report.get("macro_f1"))
    coverage = _finite_metric("coverage", report.get("coverage"))
    accepted_accuracy = _finite_metric("accepted_accuracy", report.get("accepted_accuracy"))
    failures: list[str] = []
    if macro_f1 < min_macro_f1:
        failures.append(f"macro_f1={macro_f1:.4f} < {min_macro_f1:.2f}")
    if coverage < min_coverage:
        failures.append(f"coverage={coverage:.4f} < {min_coverage:.2f}")
    if accepted_accuracy < min_accepted_accuracy:
        failures.append(f"accepted_accuracy={accepted_accuracy:.4f} < {min_accepted_accuracy:.2f}")
    if failures:
        raise ValueError("Curated validation regression gate failed: " + ", ".join(failures))
    return {
        "macro_f1": macro_f1,
        "coverage": coverage,
        "accepted_accuracy": accepted_accuracy,
    }


def run_regression_gate(curated_dir: Path = REPO_ROOT / "data" / "curated") -> dict[str, float]:
    """Train calibrated model on curated train split and check validation floors."""
    with tempfile.TemporaryDirectory() as directory:
        model = Path(directory) / "curated-cal.joblib"
        train_calibrated(curated_dir, model, seed=CURATED_SEED, folds=CURATED_FOLDS)
        report = evaluate(curated_dir, model, split="validation")
    return check_regression_thresholds(report)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "check",
        nargs="?",
        choices=("datasets", "regression", "all"),
        default="all",
        help="Which CI check to execute (default: all).",
    )
    args = parser.parse_args(argv)
    try:
        if args.check in ("datasets", "all"):
            counts = verify_datasets()
            print(f"datasets OK: {counts}")
        if args.check in ("regression", "all"):
            metrics = run_regression_gate()
            print(
                "curated validation OK: "
                f"macro_f1={metrics['macro_f1']:.4f}, "
                f"coverage={metrics['coverage']:.4f}, "
                f"accepted_accuracy={metrics['accepted_accuracy']:.4f}"
            )
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
