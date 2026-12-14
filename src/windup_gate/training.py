"""Train only on the train split; validation and test are never fitted."""

import platform
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import sklearn
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline

from windup_gate.data import Example, fingerprint, load_splits
from windup_gate.types import TFIDF_ARTIFACT_KIND


def _pipeline(seed: int) -> Pipeline:
    return Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
            ("classifier", LogisticRegression(C=4.0, max_iter=1000, random_state=seed)),
        ]
    )


def _common_metadata(
    rows: Sequence[Example], *, seed: int, train_hash: str, labels: list[str], score_kind: str
) -> dict[str, Any]:
    counts = Counter(row.label for row in rows)
    return {
        "artifact_kind": TFIDF_ARTIFACT_KIND,
        "labels": labels,
        "train_fingerprint": train_hash,
        "train_count": len(rows),
        "train_class_counts": dict(counts),
        "majority_label": counts.most_common(1)[0][0],
        "data_sources": sorted({row.source for row in rows}),
        "seed": seed,
        "sklearn_version": sklearn.__version__,
        "python_version": platform.python_version(),
        "created_at_utc": datetime.now(UTC).isoformat(),
        "score_kind": score_kind,
        "config": {"ngram_range": [1, 2], "sublinear_tf": True, "C": 4.0},
    }


def train(directory: Path, output: Path, *, seed: int = 42) -> dict[str, Any]:
    rows = load_splits(directory)["train"]
    sorted_labels = sorted({row.label for row in rows})
    pipeline = _pipeline(seed)
    pipeline.fit([row.text for row in rows], [row.label for row in rows])
    train_hash = fingerprint(rows)
    metadata = {
        "model_version": f"tfidf-logreg-v1-{train_hash[:12]}",
        **_common_metadata(
            rows,
            seed=seed,
            train_hash=train_hash,
            labels=sorted_labels,
            score_kind="uncalibrated_probability",
        ),
    }
    output = Path(output)
    if output.exists():
        raise ValueError(f"Output already exists: {output}; choose a new model path")
    output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"schema_version": 1, "pipeline": pipeline, "metadata": metadata}, output)
    return metadata


def train_calibrated(
    directory: Path,
    output: Path,
    *,
    seed: int = 42,
    folds: int = 5,
) -> dict[str, Any]:
    """Fit the base pipeline and calibrate it on grouped train folds only.

    Sigmoid calibration uses out-of-fold scores from ``GroupKFold``. The base
    pipeline stored in the artifact is fitted on the whole train split for
    feature checks; the calibrator is fitted only on fold predictions. The
    validation split is never used here.
    """

    rows = load_splits(directory)["train"]
    texts = [row.text for row in rows]
    labels = [row.label for row in rows]
    groups = [row.group_id for row in rows]
    sorted_labels = sorted(set(labels))
    expected_label_set = set(sorted_labels)
    if not 2 <= folds <= len(set(groups)):
        raise ValueError("folds must be between 2 and the number of train groups")
    splitter = GroupKFold(n_splits=folds)
    split_indices = list(splitter.split(texts, labels, groups))
    fold_metadata: list[dict[str, int]] = []
    for train_index, calibration_index in split_indices:
        fold_labels = {labels[index] for index in train_index}
        if fold_labels != expected_label_set:
            raise ValueError("Every calibration fold must contain all labels")
        fold_metadata.append(
            {
                "train_count": len(train_index),
                "calibration_count": len(calibration_index),
                "train_group_count": len({groups[index] for index in train_index}),
                "calibration_group_count": len({groups[index] for index in calibration_index}),
            }
        )
    base_pipeline = _pipeline(seed)
    base_pipeline.fit(texts, labels)
    calibrated = CalibratedClassifierCV(
        estimator=clone(base_pipeline),
        method="sigmoid",
        cv=split_indices,
        ensemble=False,  # pyright: ignore[reportArgumentType]
    )
    calibrated.fit(texts, labels)
    train_hash = fingerprint(rows)
    metadata = {
        "model_version": f"tfidf-logreg-calibrated-v1-{train_hash[:12]}",
        "base_model_version": f"tfidf-logreg-v1-{train_hash[:12]}",
        **_common_metadata(
            rows,
            seed=seed,
            train_hash=train_hash,
            labels=sorted_labels,
            score_kind="sigmoid_calibrated_probability",
        ),
        "calibration": {
            "method": "sigmoid",
            "ensemble": False,
            "cv": "GroupKFold",
            "n_splits": folds,
            "folds": fold_metadata,
        },
    }
    output = Path(output)
    if output.exists():
        raise ValueError(f"Output already exists: {output}; choose a new model path")
    output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "schema_version": 2,
            "pipeline": calibrated,
            "base_pipeline": base_pipeline,
            "metadata": metadata,
        },
        output,
    )
    return metadata
