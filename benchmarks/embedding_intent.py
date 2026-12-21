"""Compare TF-IDF, keyword rules and a small multilingual embedding encoder.

The encoder is loaded from the local Hugging Face cache with local_files_only.
Run from the repository root:

    HF_HUB_OFFLINE=1 .venv/bin/python benchmarks/embedding_intent.py \
        --output reports/embedding-comparison.json

The final test split is not read for evaluation; only train and validation are
loaded. The embedding model is optional and must be prepared before the run.
"""

import argparse
import importlib
import json
import os
import platform
import tempfile
import time
from pathlib import Path
from typing import Any

import sklearn
from _common import memory_mb, percentile
from sklearn.metrics import f1_score

from windup_gate.baselines import KEYWORD_RULES_LABELS, classify
from windup_gate.data import fingerprint, load_splits
from windup_gate.evaluation import calibration_summary
from windup_gate.policy import Policy
from windup_gate.specialists.embeddings import EmbeddingIntentClassifier
from windup_gate.specialists.intent import IntentClassifier
from windup_gate.training import train
from windup_gate.types import DEFAULT_FALLBACK_LABEL, Prediction

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DEFAULT_TEXT = "Przetłumacz wiadomość na angielski"


def timed_predictions(model: Any, texts: list[str], repeats: int) -> list[float]:
    values: list[float] = []
    for _ in range(repeats):
        for text in texts:
            start = time.perf_counter()
            model.predict(text)
            values.append((time.perf_counter() - start) * 1000)
    return values


def model_metrics(model: Any, rows: list[Any]) -> dict[str, Any]:
    truth = [row.label for row in rows]
    predictions: list[Prediction] = [model.predict(row.text) for row in rows]
    policy = Policy()
    accepted = [
        prediction for prediction in predictions if policy.rejection_reason(prediction) is None
    ]
    correct = sum(
        prediction.label == row.label
        for prediction, row in zip(predictions, rows, strict=True)
        if policy.rejection_reason(prediction) is None
    )
    summary = calibration_summary(predictions, truth)
    return {
        **summary,
        "accepted_count": len(accepted),
        "coverage": len(accepted) / len(rows),
        "accepted_accuracy": correct / len(accepted) if accepted else None,
    }


def timed_rules(rows: list[Any], repeats: int) -> list[float]:
    values: list[float] = []
    for _ in range(repeats):
        for row in rows:
            start = time.perf_counter()
            classify(row.text)
            values.append((time.perf_counter() - start) * 1000)
    return values


def _rules_supported(rows: list[Any]) -> bool:
    return frozenset(row.label for row in rows) == KEYWORD_RULES_LABELS


def _rule_metrics(rows: list[Any]) -> dict[str, Any]:
    truth = [row.label for row in rows]
    results = [classify(row.text) for row in rows]
    guesses = [result.label for result in results]
    non_other = [
        (row, result)
        for row, result in zip(rows, results, strict=True)
        if result.label != DEFAULT_FALLBACK_LABEL
    ]
    correct = sum(row.label == result.label for row, result in non_other)
    return {
        "accuracy": sum(
            expected == predicted for expected, predicted in zip(truth, guesses, strict=True)
        )
        / len(rows),
        "macro_f1": float(
            f1_score(
                truth,
                guesses,
                labels=sorted(KEYWORD_RULES_LABELS),
                average="macro",
                zero_division=0,  # pyright: ignore[reportArgumentType]
            )
        ),
        "non_other_count": len(non_other),
        "non_other_coverage": len(non_other) / len(rows),
        "non_other_accuracy": correct / len(non_other) if non_other else None,
    }


def rule_metrics(rows: list[Any]) -> dict[str, Any] | None:
    if not _rules_supported(rows):
        return None
    return _rule_metrics(rows)


def keyword_rules_report(rows: list[Any], *, repeats: int) -> dict[str, Any] | None:
    if not _rules_supported(rows):
        return None
    prediction_ms = timed_rules(rows, repeats)
    return {
        **_rule_metrics(rows),
        "fit_ms": 0.0,
        "artifact_bytes": 0,
        "predict_ms": {
            "p50": percentile(prediction_ms, 50),
            "p95": percentile(prediction_ms, 95),
            "count": len(prediction_ms),
        },
    }


def encoder_size(model: Any) -> int | None:
    name = getattr(getattr(model._first_module(), "auto_model", None), "name_or_path", None)
    if not isinstance(name, str):
        return None
    cache = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "hub"
    root = cache / ("models--" + name.replace("/", "--"))
    snapshots = root / "snapshots"
    if not snapshots.exists():
        return None
    files = [path for snapshot in snapshots.iterdir() for path in snapshot.rglob("*")]
    return sum(path.stat().st_size for path in files if path.is_file())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "curated")
    parser.add_argument("--encoder", default=DEFAULT_MODEL)
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be at least 1")

    try:
        sentence_transformers = importlib.import_module("sentence_transformers")
        sentence_transformer_cls = sentence_transformers.SentenceTransformer
    except ImportError:
        print("error: install the embeddings extra: uv sync --locked --extra embeddings")
        return 2
    try:
        torch = importlib.import_module("torch")
        transformers = importlib.import_module("transformers")
    except ImportError:
        torch = None
        transformers = None

    splits = load_splits(args.data)
    train_rows = splits["train"]
    validation_rows = splits["validation"]
    texts = [row.text for row in train_rows]
    labels = [row.label for row in train_rows]

    encoder_start = time.perf_counter()
    encoder = sentence_transformer_cls(args.encoder, local_files_only=True)
    encoder_load_ms = (time.perf_counter() - encoder_start) * 1000
    encoder_bytes = encoder_size(encoder)

    def encode(values: list[str]) -> Any:
        return encoder.encode(values, normalize_embeddings=True)

    with tempfile.TemporaryDirectory() as directory:
        tfidf_path = Path(directory) / "tfidf.joblib"
        tfidf_start = time.perf_counter()
        train(args.data, tfidf_path)
        tfidf_fit_ms = (time.perf_counter() - tfidf_start) * 1000
        tfidf = IntentClassifier.load(tfidf_path)
        tfidf_bytes = tfidf_path.stat().st_size

        embedding_start = time.perf_counter()
        embedding = EmbeddingIntentClassifier.fit(
            texts,
            labels,
            encoder=encode,
            model_name=args.encoder,
            train_rows=train_rows,
        )
        embedding_fit_ms = (time.perf_counter() - embedding_start) * 1000
        embedding_path = Path(directory) / "embedding.joblib"
        embedding.save(embedding_path)
        embedding_bytes = embedding_path.stat().st_size

    evaluation_texts = [row.text for row in validation_rows]
    tfidf_prediction_ms = timed_predictions(tfidf, evaluation_texts, args.repeats)
    embedding_prediction_ms = timed_predictions(embedding, evaluation_texts, args.repeats)
    keyword_rules = keyword_rules_report(validation_rows, repeats=args.repeats)
    limitations = [
        "Validation has 50 synthetic examples; differences are noisy.",
        "Thresholds and coverage use the default Policy only; no tuning in this comparison.",
        "Embedding model is multilingual but mini-sized; a larger model may differ.",
        "Encoder is loaded from local cache; no network or download is performed.",
        "Test split is not evaluated; this is not a final quality claim.",
        "Rules have no probability scores, so Brier and log loss apply only to model variants.",
    ]
    if keyword_rules is None:
        limitations.append(
            "keyword_rules is null because the dataset taxonomy differs from the v1 rule labels."
        )

    embedding_dimension = encoder.get_embedding_dimension()
    report = {
        "scope": "intent classification on validation; not task completion",
        "encoder": {
            "model": args.encoder,
            "license": "apache-2.0",
            "dimension": int(embedding_dimension) if embedding_dimension is not None else None,
            "local_files_only": True,
            "disk_bytes": encoder_bytes,
            "load_ms": encoder_load_ms,
        },
        "data": {
            "source": sorted({row.source for row in train_rows + validation_rows}),
            "train_count": len(train_rows),
            "validation_count": len(validation_rows),
            "train_fingerprint": fingerprint(train_rows),
            "validation_fingerprint": fingerprint(validation_rows),
            "test_used_for_evaluation": False,
        },
        "methods": {
            "tfidf": {
                **model_metrics(tfidf, validation_rows),
                "fit_ms": tfidf_fit_ms,
                "artifact_bytes": tfidf_bytes,
                "predict_ms": {
                    "p50": percentile(tfidf_prediction_ms, 50),
                    "p95": percentile(tfidf_prediction_ms, 95),
                    "count": len(tfidf_prediction_ms),
                },
            },
            "keyword_rules": keyword_rules,
            "embedding": {
                **model_metrics(embedding, validation_rows),
                "fit_ms": embedding_fit_ms,
                "artifact_bytes": embedding_bytes,
                "predict_ms": {
                    "p50": percentile(embedding_prediction_ms, 50),
                    "p95": percentile(embedding_prediction_ms, 95),
                    "count": len(embedding_prediction_ms),
                },
            },
        },
        "environment": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "cpu_count": os.cpu_count(),
            "python": platform.python_version(),
            "scikit_learn": sklearn.__version__,
            "sentence_transformers": sentence_transformers.__version__,
            "torch": None if torch is None else torch.__version__,
            "transformers": None if transformers is None else transformers.__version__,
            "memory_peak_mb_after_benchmark": memory_mb(),
        },
        "limitations": limitations,
        "notes": [
            "Predict timing includes one encoder/text or TF-IDF transform per call.",
            "Fit time includes artifact writing for TF-IDF and train encoding for embeddings.",
            "No LLM or API was called.",
        ],
    }
    text = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
