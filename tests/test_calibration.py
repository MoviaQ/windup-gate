import random
from pathlib import Path

import joblib
import pytest

from windup_gate.data import load_splits
from windup_gate.evaluation import (
    calibration_summary,
    compare_calibration,
    evaluate,
    select_policy_thresholds,
)
from windup_gate.policy import Policy
from windup_gate.specialists.intent import IntentClassifier, ModelError
from windup_gate.training import train, train_calibrated
from windup_gate.types import LEGACY_V1_LABELS, Prediction

DATA = Path(__file__).resolve().parents[1] / "data" / "demo"


@pytest.fixture
def artifacts(tmp_path):
    uncalibrated = tmp_path / "intent.joblib"
    calibrated = tmp_path / "intent-calibrated.joblib"
    train(DATA, uncalibrated)
    train_calibrated(DATA, calibrated, folds=5)
    return uncalibrated, calibrated


def prediction(label, score, margin, *, has_features=True):
    return Prediction(
        label=label,
        score=score,
        margin=margin,
        model_version="test",
        scores={label: score},
        has_features=has_features,
    )


def test_calibrated_artifact_round_trip(tmp_path):
    path = tmp_path / "calibrated.joblib"
    metadata = train_calibrated(DATA, path, folds=5)
    assert metadata["score_kind"] == "sigmoid_calibrated_probability"
    assert metadata["calibration"]["n_splits"] == 5
    assert len(metadata["calibration"]["folds"]) == 5
    assert sum(fold["calibration_count"] for fold in metadata["calibration"]["folds"]) == len(
        load_splits(DATA)["train"]
    )

    model = IntentClassifier.load(path)
    result = model.predict("Przetłumacz wiadomość na angielski")
    assert result.label == "translate"
    assert result.score_kind == "sigmoid_calibrated_probability"
    assert sum(result.scores.values()) == pytest.approx(1)
    assert result.has_features
    assert not model.predict("qxzvjk 987654321").has_features
    assert Policy().rejection_reason(result) is None


def test_evaluate_accepts_calibrated_artifact(artifacts):
    _, calibrated = artifacts
    report = evaluate(DATA, calibrated, split="validation")
    assert report["model_metadata"]["score_kind"] == "sigmoid_calibrated_probability"
    assert 0 <= report["macro_f1"] <= 1
    assert 0 <= report["coverage"] <= 1


def test_legacy_schema_without_score_kind_still_loads(tmp_path):
    path = tmp_path / "legacy.joblib"
    train(DATA, path)
    payload = joblib.load(path)
    del payload["metadata"]["score_kind"]
    joblib.dump(payload, path)
    model = IntentClassifier.load(path)
    assert model.predict("Przetłumacz ten list").score_kind == "uncalibrated_probability"


def test_calibration_folds_keep_groups_together(tmp_path):
    path = tmp_path / "calibrated.joblib"
    metadata = train_calibrated(DATA, path, folds=5)
    train_groups = len({row.group_id for row in load_splits(DATA)["train"]})
    for fold in metadata["calibration"]["folds"]:
        assert fold["train_group_count"] + fold["calibration_group_count"] == train_groups
        assert fold["train_count"] + fold["calibration_count"] == len(load_splits(DATA)["train"])


def test_calibrated_base_pipeline_ignores_held_out_tokens(tmp_path, write_split_records):
    directory = write_split_records(
        load_splits(DATA),
        tmp_path / "data",
        transform=lambda split, row: f"{row.text} unique{split}word",
    )
    path = tmp_path / "calibrated.joblib"
    train_calibrated(directory, path, folds=5)
    model = IntentClassifier.load(path)
    vocabulary = model.base_pipeline.named_steps["tfidf"].vocabulary_
    assert "uniquetrainword" in vocabulary
    assert "uniquevalidationword" not in vocabulary
    assert "uniquetestword" not in vocabulary


def test_calibrated_training_never_overwrites(tmp_path):
    path = tmp_path / "calibrated.joblib"
    train_calibrated(DATA, path, folds=5)
    before = path.read_bytes()
    with pytest.raises(ValueError, match="already exists"):
        train_calibrated(DATA, path, folds=5)
    assert path.read_bytes() == before


def test_invalid_calibrated_artifact_is_rejected(tmp_path, artifacts):
    _, calibrated = artifacts
    payload = joblib.load(calibrated)
    del payload["base_pipeline"]
    joblib.dump(payload, calibrated)
    with pytest.raises(ModelError):
        IntentClassifier.load(calibrated)


def test_threshold_selection_meets_accuracy_target():
    truth = ["translate"] * 5
    predictions = [
        prediction("translate", 0.95, 0.80),
        prediction("translate", 0.90, 0.70),
        prediction("translate", 0.80, 0.60),
        prediction("summarize", 0.90, 0.50),
        prediction("translate", 0.40, 0.05),
    ]
    selection = select_policy_thresholds(
        predictions, truth, target_accuracy=0.99, target_coverage=0.5
    )
    assert selection["accuracy_target_met"] is True
    assert selection["goal_met"] is True
    selected = selection["selected"]
    assert selected["accepted_count"] == 3
    assert selected["coverage"] == pytest.approx(0.6)
    assert selected["accepted_accuracy"] == 1.0
    assert selection["selection_kind"] == "max_coverage_at_target_accuracy"


def test_threshold_selection_reports_unreachable_target():
    truth = ["translate"] * 3
    predictions = [prediction("summarize", 0.99, 0.90) for _ in truth]
    selection = select_policy_thresholds(predictions, truth, target_accuracy=1.0)
    assert selection["accuracy_target_met"] is False
    assert selection["goal_met"] is False
    assert selection["selection_kind"] == "best_available_accuracy"
    assert selection["selected"]["accepted_accuracy"] == 0.0


def test_threshold_selection_with_no_accepted_predictions():
    truth = ["other"] * 3
    predictions = [prediction("other", 0.99, 0.90) for _ in truth]
    selection = select_policy_thresholds(predictions, truth)
    assert selection["accuracy_target_met"] is False
    assert selection["goal_met"] is False
    assert selection["selected"] is None
    assert selection["coverage_target_selected"] is None
    assert selection["curve"] == []


def test_threshold_selection_reports_coverage_shortfall():
    truth = ["translate", "other", "other", "other"]
    predictions = [
        prediction("translate", 0.99, 0.90),
        prediction("other", 0.99, 0.90),
        prediction("other", 0.99, 0.90),
        prediction("other", 0.99, 0.90),
    ]
    selection = select_policy_thresholds(
        predictions, truth, target_accuracy=0.95, target_coverage=0.50
    )
    assert selection["accuracy_target_met"] is True
    assert selection["goal_met"] is False


def test_threshold_selection_rejects_empty_input():
    with pytest.raises(ValueError):
        select_policy_thresholds([], [])


def test_threshold_selection_rejects_out_of_range_scores():
    with pytest.raises(ValueError):
        select_policy_thresholds([prediction("translate", 1.2, 0.5)], ["translate"])


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), float("-inf"), True])
@pytest.mark.parametrize("field", ["score", "margin"])
def test_threshold_selection_rejects_nonfinite_or_bool_values(field, bad_value):
    if field == "score":
        predictions = [prediction("translate", bad_value, 0.5)]
    else:
        predictions = [prediction("translate", 0.9, bad_value)]
    with pytest.raises(ValueError, match=f"prediction.{field}"):
        select_policy_thresholds(predictions, ["translate"])


def test_threshold_selection_matches_brute_force_reference():
    rng = random.Random(20261214)  # noqa: S311 - deterministic property test seed
    labels = ("translate", "summarize", "other")
    for _ in range(30):
        n = rng.randint(5, 25)
        predictions = [
            prediction(
                rng.choice(labels),
                round(rng.uniform(0.0, 1.0), 3),
                round(rng.uniform(0.0, 1.0), 3),
                has_features=rng.random() > 0.15,
            )
            for _ in range(n)
        ]
        truth = [rng.choice(labels) for _ in range(n)]
        actual = select_policy_thresholds(
            predictions, truth, target_accuracy=0.8, target_coverage=0.3
        )

        scores = sorted({0.0, *(p.score for p in predictions)})
        margins = sorted({0.0, *(p.margin for p in predictions)})
        ref_points = []
        for s in scores:
            for m in margins:
                policy = Policy(min_score=s, min_margin=m)
                acc = [
                    (p, y)
                    for p, y in zip(predictions, truth, strict=True)
                    if policy.rejection_reason(p) is None
                ]
                if acc:
                    hits = sum(p.label == y for p, y in acc)
                    ref_points.append(
                        {
                            "min_score": s,
                            "min_margin": m,
                            "accepted_count": len(acc),
                            "accepted_correct": hits,
                            "coverage": len(acc) / n,
                            "accepted_accuracy": hits / len(acc),
                        }
                    )
        if not ref_points:
            assert actual["selected"] is None
            continue
        meeting = [pt for pt in ref_points if pt["accepted_accuracy"] >= 0.8]
        expected = (
            max(
                meeting,
                key=lambda pt: (
                    pt["coverage"],
                    pt["accepted_accuracy"],
                    pt["min_score"],
                    pt["min_margin"],
                ),
            )
            if meeting
            else max(
                ref_points,
                key=lambda pt: (
                    pt["accepted_accuracy"],
                    pt["coverage"],
                    pt["min_score"],
                    pt["min_margin"],
                ),
            )
        )
        assert actual["selected"] == expected


def test_threshold_selection_scales_to_thousands_with_bounded_grid():
    count = 2_000
    predictions = [
        prediction(
            "translate",
            score=0.5 + 0.5 * (idx / count),
            margin=0.1 + 0.8 * (idx / count),
        )
        for idx in range(count)
    ]
    truth = ["translate" if idx >= 200 else "summarize" for idx in range(count)]
    selection = select_policy_thresholds(
        predictions, truth, target_accuracy=0.95, target_coverage=0.5, max_grid=50
    )
    assert selection["accuracy_target_met"] is True
    assert selection["goal_met"] is True
    assert selection["selected"]["accepted_accuracy"] >= 0.95
    assert selection["selected"]["coverage"] >= 0.5
    assert selection["curve"]


def test_threshold_selection_keeps_close_scores_apart():
    truth = ["translate", "translate"]
    predictions = [
        prediction("translate", 0.60002, 0.90),
        prediction("summarize", 0.60001, 0.90),
    ]
    selection = select_policy_thresholds(
        predictions, truth, target_accuracy=1.0, target_coverage=0.4
    )
    assert selection["accuracy_target_met"] is True
    assert selection["selected"]["accepted_count"] == 1
    assert selection["selected"]["accepted_accuracy"] == 1.0


def test_threshold_selection_coverage_goal():
    truth = ["translate", "translate", "summarize", "summarize", "other"]
    predictions = [
        prediction("translate", 0.90, 0.60),
        prediction("translate", 0.80, 0.50),
        prediction("summarize", 0.70, 0.40),
        prediction("other", 0.60, 0.30),
        prediction("translate", 0.50, 0.20),
    ]
    selection = select_policy_thresholds(predictions, truth, target_coverage=0.4)
    selected = selection["coverage_target_selected"]
    assert selected is not None
    assert selected["coverage"] >= 0.4


def test_calibration_summary_scores_perfect_predictions():
    truth = ["translate", "summarize"]
    predictions = [
        Prediction(
            label="translate",
            score=1.0,
            margin=1.0,
            model_version="test",
            scores={label: 1.0 if label == "translate" else 0.0 for label in LEGACY_V1_LABELS},
        ),
        Prediction(
            label="summarize",
            score=1.0,
            margin=1.0,
            model_version="test",
            scores={label: 1.0 if label == "summarize" else 0.0 for label in LEGACY_V1_LABELS},
        ),
    ]
    summary = calibration_summary(predictions, truth)
    assert summary["accuracy"] == 1.0
    assert summary["brier_score"] == 0.0
    assert summary["expected_calibration_error"] == pytest.approx(0.0)
    with pytest.raises(ValueError):
        calibration_summary(predictions, truth[:1])
    broken = [
        Prediction(
            label="translate",
            score=0.5,
            margin=0.5,
            model_version="test",
            scores=dict.fromkeys(LEGACY_V1_LABELS, 0.1),
        )
    ]
    with pytest.raises(ValueError, match="sum to 1"):
        calibration_summary(broken, ["translate"])


def test_calibration_summary_rejects_label_outside_taxonomy_or_not_argmax():
    scores = {"a": 0.9, "b": 0.1}
    with pytest.raises(ValueError, match="label"):
        calibration_summary(
            [
                Prediction(
                    label="invented",
                    score=0.9,
                    margin=0.8,
                    model_version="test",
                    scores=scores,
                )
            ],
            ["a"],
        )
    with pytest.raises(ValueError, match="highest-scoring"):
        calibration_summary(
            [
                Prediction(
                    label="b",
                    score=0.9,
                    margin=0.8,
                    model_version="test",
                    scores=scores,
                )
            ],
            ["a"],
        )


@pytest.mark.parametrize("bad_score", [float("nan"), float("inf"), float("-inf"), True, "0.9"])
def test_calibration_summary_rejects_invalid_score_values(bad_score):
    with pytest.raises(ValueError, match=r"prediction\.scores"):
        calibration_summary(
            [
                Prediction(
                    label="a",
                    score=0.9,
                    margin=0.8,
                    model_version="test",
                    scores={"a": bad_score, "b": 0.1},
                )
            ],
            ["a"],
        )


@pytest.mark.parametrize(
    "bad_score_kind",
    [None, "", "   ", "uncalibrated_probability", "embedding_logreg_probability"],
)
def test_calibrated_artifact_requires_calibrated_score_kind(tmp_path, bad_score_kind):
    path = tmp_path / "calibrated.joblib"
    train_calibrated(DATA, path, folds=5)
    payload = joblib.load(path)
    if bad_score_kind is None:
        del payload["metadata"]["score_kind"]
    else:
        payload["metadata"]["score_kind"] = bad_score_kind
    joblib.dump(payload, path)
    with pytest.raises(ModelError, match="sigmoid_calibrated_probability"):
        IntentClassifier.load(path)


def test_compare_calibration_reports_both_variants_and_errors(artifacts):
    uncalibrated, calibrated = artifacts
    report = compare_calibration(DATA, uncalibrated, calibrated)
    assert report["split"] == "validation"
    assert report["count"] == len(load_splits(DATA)["validation"])
    assert set(report["variants"]) == {"uncalibrated", "calibrated"}
    for variant in report["variants"].values():
        assert 0 <= variant["accuracy"] <= 1
        assert variant["brier_score"] >= 0
        assert variant["log_loss"] >= 0
        assert variant["reliability"]
        assert "selected" in variant["threshold_selection"]
        assert variant["threshold_selection"]["curve"]
        for error in variant["errors"]:
            assert "accepted_default" in error
            assert "accepted_selected" in error
    assert report["calibration_delta"]["accuracy"] == pytest.approx(
        report["variants"]["calibrated"]["accuracy"]
        - report["variants"]["uncalibrated"]["accuracy"]
    )


def test_calibrated_fit_ignores_held_out_text_changes(tmp_path, write_split_records):
    splits = load_splits(DATA)
    first = write_split_records(
        splits,
        tmp_path / "first",
        transform=lambda split, row: row.text if split == "train" else f"{row.text} changed{split}",
    )
    second = write_split_records(
        splits,
        tmp_path / "second",
        transform=lambda split, row: row.text if split == "train" else f"{row.text} other{split}",
    )
    first_model = tmp_path / "first.joblib"
    second_model = tmp_path / "second.joblib"
    train_calibrated(first, first_model, folds=5)
    train_calibrated(second, second_model, folds=5)
    first_prediction = IntentClassifier.load(first_model).predict("Przetłumacz ten list")
    second_prediction = IntentClassifier.load(second_model).predict("Przetłumacz ten list")
    assert first_prediction.label == second_prediction.label
    assert first_prediction.score == pytest.approx(second_prediction.score)


def test_compare_calibration_rejects_different_train_fingerprints(artifacts):
    uncalibrated, calibrated = artifacts
    payload = joblib.load(calibrated)
    payload["metadata"]["train_fingerprint"] = "different"
    joblib.dump(payload, calibrated)
    with pytest.raises(ValueError, match="train split"):
        compare_calibration(DATA, uncalibrated, calibrated)


def test_compare_calibration_rejects_swapped_variants(artifacts):
    uncalibrated, calibrated = artifacts
    with pytest.raises(ValueError):
        compare_calibration(DATA, calibrated, uncalibrated)


def test_compare_calibration_rejects_test_split(artifacts):
    uncalibrated, calibrated = artifacts
    with pytest.raises(ValueError):
        compare_calibration(DATA, uncalibrated, calibrated, split="test")
