"""Compare the TF-IDF, keyword-rule and hybrid routers on curated validation.

Run from the repository root:

    .venv/bin/python benchmarks/router_comparison.py \
        --output reports/hybrid-router-validation.json

Models are trained on the train split into a temporary directory. The test split
is read only by ``load_splits()`` for structural checks, never evaluated.
"""

import argparse
import json
import platform
import tempfile
import time
from pathlib import Path
from typing import Any

import sklearn
from _common import percentile
from sklearn.metrics import f1_score

from windup_gate.data import Example, fingerprint, load_splits
from windup_gate.policy import Policy
from windup_gate.router import HybridRouter, KeywordRuleRouter
from windup_gate.specialists.intent import IntentClassifier
from windup_gate.training import train, train_calibrated
from windup_gate.types import LEGACY_V1_LABELS, Router

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "curated"
REPEATS = 20


def measure(router: Router, rows: list[Example]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    policy = Policy()
    records: list[dict[str, Any]] = []
    for row in rows:
        prediction = router.predict(row.text)
        records.append(
            {
                "predicted": prediction.label,
                "accepted": policy.rejection_reason(prediction) is None,
                "score_kind": prediction.score_kind,
            }
        )
    latencies: list[float] = []
    for _ in range(REPEATS):
        for row in rows:
            start = time.perf_counter()
            router.predict(row.text)
            latencies.append((time.perf_counter() - start) * 1000)
    truth = [row.label for row in rows]
    guesses = [record["predicted"] for record in records]
    accepted = [(r, e) for r, e in zip(records, truth, strict=True) if r["accepted"]]
    correct = sum(r["predicted"] == e for r, e in accepted)
    metrics = {
        "accuracy": sum(g == e for g, e in zip(guesses, truth, strict=True)) / len(rows),
        "macro_f1": float(f1_score(truth, guesses, labels=list(LEGACY_V1_LABELS), average="macro")),
        "accepted_count": len(accepted),
        "accepted_correct": correct,
        "coverage": len(accepted) / len(rows),
        "accepted_accuracy": correct / len(accepted) if accepted else None,
        "latency_ms_p50": percentile(latencies, 50),
        "latency_ms_p95": percentile(latencies, 95),
    }
    return metrics, records


def compare(rows: list[Example], model: IntentClassifier) -> dict[str, Any]:
    routers: dict[str, Router] = {
        "tfidf": model,
        "rules": KeywordRuleRouter(),
        "hybrid": HybridRouter(model, model_version=model.metadata["model_version"]),
    }
    results = {name: measure(router, rows) for name, router in routers.items()}
    differences = []
    for index, row in enumerate(rows):
        base, hybrid = results["tfidf"][1][index], results["hybrid"][1][index]
        if (base["predicted"], base["accepted"]) == (hybrid["predicted"], hybrid["accepted"]):
            continue
        differences.append(
            {
                "id": row.id,
                "text": row.text,
                "expected": row.label,
                "tfidf": {k: base[k] for k in ("predicted", "accepted")},
                "hybrid": {k: hybrid[k] for k in ("predicted", "accepted", "score_kind")},
            }
        )
    hybrid_errors = [
        {"id": row.id, "text": row.text, "expected": row.label, **record}
        for row, record in zip(rows, results["hybrid"][1], strict=True)
        if record["predicted"] != row.label
    ]
    return {
        "model_version": model.metadata["model_version"],
        "routers": {name: metrics for name, (metrics, _) in results.items()},
        "tfidf_vs_hybrid": differences,
        "hybrid_errors": hybrid_errors,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    splits = load_splits(DATA)
    rows = splits["validation"]
    policy = Policy()
    variants = {}
    with tempfile.TemporaryDirectory() as directory:
        for name, trainer in (("calibrated", train_calibrated), ("uncalibrated", train)):
            path = Path(directory) / f"{name}.joblib"
            trainer(DATA, path)
            variants[name] = compare(rows, IntentClassifier.load(path))
    report = {
        "split": "validation",
        "count": len(rows),
        "split_fingerprint": fingerprint(rows),
        "policy": {"min_score": policy.min_score, "min_margin": policy.min_margin},
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "sklearn": sklearn.__version__,
        },
        "variants": variants,
    }
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
