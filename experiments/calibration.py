"""WG-010 isolated calibration experiment: baseline vs sigmoid calibration.

Offline sklearn only. Trains on curated train, tunes thresholds on curated
validation. The frozen final test split is never opened here.

Reproduce from the repo root::

    .venv/bin/python experiments/calibration.py
"""

import argparse
import json
import platform
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline

sys.path.insert(0, str(Path(__file__).resolve().parent))

from calibration_data import (
    SCHEMA,
    CalibrationRow,
    file_sha256,
    fingerprint_rows,
    load_artifact,
    load_calibration_data,
    save_artifact,
)
from calibration_metrics import (  # noqa: E402  # noqa: E402  # noqa: E402
    acceptance_flags,
    brier_score,
    build_row_predictions,
    expected_calibration_error,
    frontier_curve,
    grid_results,
    select_thresholds,
)

from windup_gate.types import LABELS  # noqa: E402

SEED = 42
N_SPLITS = 3
DEFAULT_SCORE = 0.6
DEFAULT_MARGIN = 0.15
SCORE_KINDS = {
    "baseline": "uncalibrated_probability",
    "calibrated": "sigmoid_calibrated_probability",
}


def make_pipeline(seed: int = SEED) -> Pipeline:
    return Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
            ("classifier", LogisticRegression(C=4.0, max_iter=1000, random_state=seed)),
        ]
    )


def make_fold_indices(labels, groups, n_splits: int = N_SPLITS, seed: int = SEED):
    """Materialize group-aware fold indices; every part holds every label."""
    labels = list(labels)
    groups = list(groups)
    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    folds = [(np.asarray(tr), np.asarray(te)) for tr, te in splitter.split(labels, labels, groups)]
    n = len(labels)
    seen: list[int] = []
    for train_idx, held_idx in folds:
        if set(train_idx) & set(held_idx):
            raise ValueError("Fold train and held-out indices overlap")
        if min(train_idx.min(), held_idx.min()) < 0 or max(train_idx.max(), held_idx.max()) >= n:
            raise ValueError("Fold indices out of range")
        train_groups = {groups[i] for i in train_idx.tolist()}
        held_groups = {groups[i] for i in held_idx.tolist()}
        if train_groups & held_groups:
            raise ValueError("Fold leaks groups between train and held-out parts")
        for part, name in ((train_idx, "train"), (held_idx, "heldout")):
            if {labels[i] for i in part.tolist()} != set(LABELS):
                raise ValueError(f"Fold {name} part misses a label")
        seen.extend(held_idx.tolist())
    if sorted(seen) != list(range(n)):
        raise ValueError("Each row must appear in exactly one held-out fold")
    return folds


def fit_models(train_rows: list[CalibrationRow], seed: int = SEED) -> dict:
    """Fit baseline and sigmoid-calibrated models on train rows only."""
    texts = [row.text for row in train_rows]
    labels = [row.label for row in train_rows]
    groups = [row.group_id for row in train_rows]
    folds = make_fold_indices(labels, groups, seed=seed)
    baseline = make_pipeline(seed)
    baseline.fit(texts, labels)
    calibrated = CalibratedClassifierCV(
        estimator=make_pipeline(seed), method="sigmoid", cv=folds, ensemble=False, n_jobs=1
    )
    calibrated.fit(texts, labels)
    if set(calibrated.classes_.tolist()) != set(LABELS):
        raise ValueError("Calibrated model classes differ from taxonomy")
    return {"baseline": baseline, "calibrated": calibrated, "folds": folds, "seed": seed}


def predict_probas_baseline(pipeline: Pipeline, texts: list[str]):
    probas = pipeline.predict_proba(list(texts))
    return np.asarray(probas), [str(c) for c in pipeline.classes_.tolist()]


def predict_probas_calibrated(model: CalibratedClassifierCV, texts: list[str]):
    probas = model.predict_proba(list(texts))
    return np.asarray(probas), [str(c) for c in model.classes_.tolist()]


def _final_tfidf(variant: str, fitted: dict):
    if variant == "baseline":
        return fitted["baseline"].named_steps["tfidf"]
    inner = fitted["calibrated"].calibrated_classifiers_[0].estimator
    return inner.named_steps["tfidf"]


def _threshold_summary(rows, flags, correct_flags, total: int, thresholds):
    correct = sum(1 for ok, good in zip(flags, correct_flags, strict=True) if ok and good)
    accepted = sum(1 for flag in flags if flag)
    return {
        "thresholds": thresholds,
        "accepted_count": int(accepted),
        "accepted_correct": int(correct),
        "accepted_accuracy": (correct / accepted) if accepted else None,
        "coverage": accepted / total,
    }


def evaluate_variant(variant, fitted, val_rows, model_version: str):
    texts = [row.text for row in val_rows]
    ids = [row.id for row in val_rows]
    expected = [row.label for row in val_rows]
    total = len(val_rows)
    if variant == "baseline":
        probas, classes = predict_probas_baseline(fitted["baseline"], texts)
    else:
        probas, classes = predict_probas_calibrated(fitted["calibrated"], texts)
    probas = probas[:, [classes.index(label) for label in LABELS]]
    tfidf = _final_tfidf(variant, fitted)
    has_features = (tfidf.transform(texts).getnnz(axis=1) > 0).tolist()
    rows = build_row_predictions(
        probas, ids, expected, model_version, SCORE_KINDS[variant], has_features
    )
    guesses = [row["predicted"] for row in rows]
    true_idx = [LABELS.index(label) for label in expected]
    correct_flags = [row["predicted"] == row["expected"] for row in rows]
    grid = grid_results(rows, total)
    selection = select_thresholds(grid, total=total)
    selected = selection["selected_thresholds"]
    default_flags = acceptance_flags(rows, DEFAULT_SCORE, DEFAULT_MARGIN)
    selected_flags = acceptance_flags(rows, **selected) if selected else [False] * total
    default_summary = _threshold_summary(
        rows,
        default_flags,
        correct_flags,
        total,
        {"min_score": DEFAULT_SCORE, "min_margin": DEFAULT_MARGIN},
    )
    selected_summary = (
        _threshold_summary(rows, selected_flags, correct_flags, total, selected)
        if selected
        else _threshold_summary(rows, selected_flags, correct_flags, total, None)
    )
    return {
        "score_kind": SCORE_KINDS[variant],
        "count": total,
        "accuracy": float(accuracy_score(expected, guesses)),
        "macro_f1": float(f1_score(expected, guesses, labels=list(LABELS), average="macro")),
        "classification_report": classification_report(
            expected, guesses, labels=list(LABELS), output_dict=True, zero_division=0
        ),
        "confusion_matrix": confusion_matrix(expected, guesses, labels=list(LABELS)).tolist(),
        "brier": float(brier_score(probas.tolist(), true_idx)),
        "ece": expected_calibration_error([row["score"] for row in rows], correct_flags),
        "default": default_summary,
        "selection": selection,
        "selected": selected_summary,
        "grid": grid,
        "frontier": frontier_curve(grid),
        "errors": [
            {
                "id": row["id"],
                "expected": row["expected"],
                "predicted": row["predicted"],
                "score": row["score"],
                "margin": row["margin"],
                "accepted_default": bool(default_flag),
                "accepted_selected": bool(selected_flag),
            }
            for row, default_flag, selected_flag in zip(
                rows, default_flags, selected_flags, strict=True
            )
            if row["predicted"] != row["expected"]
        ],
    }


def _split_info(rows: list[CalibrationRow], path: Path) -> dict:
    counts = dict(Counter(row.label for row in rows))
    return {
        "count": len(rows),
        "class_counts": {label: counts.get(label, 0) for label in LABELS},
        "fingerprint": fingerprint_rows(rows),
        "file_sha256": file_sha256(path),
    }


def run_experiment(
    data_dir: Path,
    models_root: Path,
    reports_root: Path,
    seed: int = SEED,
    run_id: str | None = None,
) -> dict:
    data_dir, models_root, reports_root = Path(data_dir), Path(models_root), Path(reports_root)
    data = load_calibration_data(data_dir)
    fitted = fit_models(data["train"], seed=seed)
    if run_id is None:
        run_id = "run-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    run_dir = models_root / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    model_version = f"wg010-calibration-{run_id}"
    variants = {
        variant: evaluate_variant(variant, fitted, data["validation"], model_version)
        for variant in ("baseline", "calibrated")
    }
    train_rows = data["train"]
    folds_meta = [
        {
            "fold": index,
            "train_ids": [train_rows[i].id for i in tr.tolist()],
            "heldout_ids": [train_rows[i].id for i in te.tolist()],
            "train_groups": sorted({train_rows[i].group_id for i in tr.tolist()}),
            "heldout_groups": sorted({train_rows[i].group_id for i in te.tolist()}),
        }
        for index, (tr, te) in enumerate(fitted["folds"])
    ]
    protocol_path = Path(__file__).resolve().parent.parent / "docs" / "calibration-protocol.md"
    uv_lock = Path(__file__).resolve().parent.parent / "uv.lock"
    report = {
        "schema": SCHEMA,
        "run_id": run_id,
        "created_at_utc": datetime.now(UTC).isoformat(),
        "seed": seed,
        "classes": list(LABELS),
        "score_kinds": dict(SCORE_KINDS),
        "target": {"accuracy": 0.95, "coverage": 0.30, "min_accepted": 15},
        "train": _split_info(data["train"], data_dir / "train.jsonl"),
        "validation": _split_info(data["validation"], data_dir / "validation.jsonl"),
        "folds": folds_meta,
        "variants": variants,
        "protocol_sha256": file_sha256(protocol_path) if protocol_path.exists() else None,
        "uv_lock_sha256": file_sha256(uv_lock) if uv_lock.exists() else None,
        "sklearn_version": sklearn.__version__,
        "python_version": platform.python_version(),
        "review": "pending",
        "final_test": "omitted: frozen test split never opened (not even a hash check)",
        "limitations": [
            "Synthetic curated v1 only; human review pending, not real-user quality.",
            "Validation holds 50 rows; threshold tuning is not independent evaluation.",
            "No 95% claim transfers to real messages; rerun after any data or code change.",
        ],
    }
    metadata = {
        "schema_version": SCHEMA,
        "model_version": model_version,
        "seed": seed,
        "run_id": run_id,
        "created_at_utc": report["created_at_utc"],
        "train_fingerprint": report["train"]["fingerprint"],
        "validation_fingerprint": report["validation"]["fingerprint"],
    }
    for name in ("baseline", "calibrated"):
        save_artifact(
            {
                "schema_version": SCHEMA,
                "kind": name,
                "model": fitted[name],
                "metadata": {**metadata, "score_kind": SCORE_KINDS[name]},
            },
            run_dir / f"{name}.joblib",
        )
    # Trust-local roundtrip: reload must reproduce identical probabilities.
    probe = [row.text for row in data["validation"]]
    for name, predictor in (
        ("baseline", predict_probas_baseline),
        ("calibrated", predict_probas_calibrated),
    ):
        original = predictor(fitted[name], probe)[0]
        reloaded = predictor(load_artifact(run_dir / f"{name}.joblib"), probe)[0]
        if not np.array_equal(original, reloaded):
            raise ValueError(f"Roundtrip mismatch for {name}")
    reports_root.mkdir(parents=True, exist_ok=True)
    json_path = reports_root / "calibration-validation.json"
    md_path = reports_root / "calibration-validation.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    return {
        "report": report,
        "run_dir": run_dir,
        "run_id": run_id,
        "fitted": fitted,
        "baseline_path": run_dir / "baseline.joblib",
        "calibrated_path": run_dir / "calibrated.joblib",
        "json_path": json_path,
        "md_path": md_path,
    }


def render_markdown(report: dict) -> str:
    train = report["train"]
    val = report["validation"]
    lines = [
        "# Kalibracja i dobór progów (WG-010)",
        "",
        f"Run: `{report['run_id']}`, data: {report['created_at_utc']}. "
        "Pełny wynik: [calibration-validation.json](calibration-validation.json).",
        "",
        "Eksperyment izolowany: trening na curated `train`, dobór progów na curated",
        "`validation`. Zamrożonego splitu `test` nie otwierano (nawet hashem).",
        "",
        "## Odtworzenie",
        "",
        "```bash",
        ".venv/bin/python experiments/calibration.py",
        "```",
        "",
        "## Wersje i źródła",
        "",
        f"- Train: {train['count']}, fingerprint `{train['fingerprint']}`.",
        f"- Validation: {val['count']}, fingerprint `{val['fingerprint']}`.",
        f"- 3 × StratifiedGroupKFold (shuffle, seed {report['seed']}), grupy rozłączne.",
        f"- Baseline TF-IDF(1,2, sublinear)+LogReg(C=4): `{report['score_kinds']['baseline']}`.",
        "- Calibrated: ten sam pipeline, CalibratedClassifierCV(sigmoid, ensemble=False): "
        f"`{report['score_kinds']['calibrated']}`.",
        f"- sklearn {report['sklearn_version']}, Python {report['python_version']}; "
        f"review: {report['review']}.",
        "",
        "## Wynik",
        "",
        "| Wariant | Acc | F1 | Brier | ECE | Default 0,6/0,15 | Wybrane |",
        "|---|---|---|---|---|---|---|",
    ]
    for variant in ("baseline", "calibrated"):
        part = report["variants"][variant]
        default = part["default"]
        selected = part["selected"]
        lines.append(
            f"| {variant} | {part['accuracy']:.4f} | {part['macro_f1']:.4f} | "
            f"{part['brier']:.4f} | {part['ece']['ece']:.4f} | "
            f"{default['accepted_correct']}/{default['accepted_count']} "
            f"(cov {default['coverage']:.2f}) | "
            f"{selected['thresholds']} {selected['accepted_correct']}/"
            f"{selected['accepted_count']} ({part['selection']['status']}) |"
        )
    lines += [
        "",
        f"Cel: acc ≥ 95% i cov ≥ 30% (min 15) na {val['count']}. Siatka 441 par.",
        "",
        "## Ograniczenia",
        "",
    ]
    lines += [f"- {item}" for item in report["limitations"]]
    lines += ["- 50 syntetycznych przykładów to nie dowód jakości ani oszczędności LLM.", ""]
    return "\n".join(lines)


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="WG-010 isolated calibration experiment")
    parser.add_argument("--data", default=str(root / "data" / "curated"))
    parser.add_argument("--models", default=str(root / "models" / "calibration-v1"))
    parser.add_argument("--reports", default=str(root / "reports"))
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    result = run_experiment(Path(args.data), Path(args.models), Path(args.reports), seed=args.seed)
    print(f"run_dir={result['run_dir']}")
    for variant, part in result["report"]["variants"].items():
        print(
            f"{variant}: acc={part['accuracy']:.4f} f1={part['macro_f1']:.4f} "
            f"brier={part['brier']:.4f} ece={part['ece']['ece']:.4f} selection={part['selection']}"
        )


if __name__ == "__main__":
    main()
