"""Evaluate intent acceptance separately from task completion."""

import math
from collections import Counter
from pathlib import Path
from typing import Any

from sklearn.metrics import classification_report, confusion_matrix, f1_score, log_loss

from windup_gate.baselines import RULES_VERSION, classify
from windup_gate.data import fingerprint, load_splits
from windup_gate.policy import Policy
from windup_gate.specialists.intent import IntentClassifier
from windup_gate.types import LABELS, Prediction


def evaluate(
    directory: Path,
    model_path: Path,
    *,
    split: str = "validation",
    min_score: float = 0.6,
    min_margin: float = 0.15,
) -> dict[str, Any]:
    if split not in ("validation", "test"):
        raise ValueError("Evaluation split must be validation or test")
    policy = Policy(min_score=min_score, min_margin=min_margin)
    splits = load_splits(directory)
    rows = splits[split]
    model = IntentClassifier.load(model_path)
    predictions = [model.predict(row.text) for row in rows]
    accepted = [
        (row, prediction)
        for row, prediction in zip(rows, predictions, strict=True)
        if policy.rejection_reason(prediction) is None
    ]
    correct = sum(row.label == prediction.label for row, prediction in accepted)
    truth = [row.label for row in rows]
    guesses = [prediction.label for prediction in predictions]
    rule_results = [classify(row.text) for row in rows]
    rule_guesses = [result.label for result in rule_results]
    non_other = [
        (row, result)
        for row, result in zip(rows, rule_results, strict=True)
        if result.label != "other"
    ]
    non_other_correct = sum(row.label == result.label for row, result in non_other)
    majority_label = model.metadata.get("majority_label")
    if not isinstance(majority_label, str):
        majority_label = Counter(row.label for row in splits["train"]).most_common(1)[0][0]
    majority_accuracy = sum(label == majority_label for label in truth) / len(rows)
    return {
        "scope": "intent classification only; not end-to-end task completion",
        "split": split,
        "count": len(rows),
        "data_sources": sorted({row.source for row in rows}),
        "split_fingerprint": fingerprint(rows),
        "model_metadata": model.metadata,
        "policy": {"min_score": min_score, "min_margin": min_margin},
        "labels": list(LABELS),
        "macro_f1": float(f1_score(truth, guesses, labels=list(LABELS), average="macro")),
        "classification_report": classification_report(
            truth,
            guesses,
            labels=list(LABELS),
            output_dict=True,
            # sklearn accepts numeric values here; its current annotation is narrower.
            zero_division=0,  # pyright: ignore[reportArgumentType]
        ),
        "confusion_matrix": confusion_matrix(truth, guesses, labels=list(LABELS)).tolist(),
        "majority_accuracy": majority_accuracy,
        "accepted_count": len(accepted),
        "accepted_correct": correct,
        "coverage": len(accepted) / len(rows),
        "accepted_accuracy": correct / len(accepted) if accepted else None,
        "errors": [
            {
                "id": row.id,
                "expected": row.label,
                "predicted": prediction.label,
                "score": prediction.score,
                "accepted": policy.rejection_reason(prediction) is None,
            }
            for row, prediction in zip(rows, predictions, strict=True)
            if row.label != prediction.label
        ],
        "baselines": {
            "majority": {
                "method": "most_frequent_label",
                "label": majority_label,
                "source": "train",
                "count": len(rows),
                "accuracy": majority_accuracy,
            },
            "keyword": {
                "method": "deterministic_keyword_rules",
                "rules_version": RULES_VERSION,
                "count": len(rows),
                "accuracy": sum(
                    expected == predicted
                    for expected, predicted in zip(truth, rule_guesses, strict=True)
                )
                / len(rows),
                "macro_f1": float(
                    f1_score(truth, rule_guesses, labels=list(LABELS), average="macro")
                ),
                "classification_report": classification_report(
                    truth,
                    rule_guesses,
                    labels=list(LABELS),
                    output_dict=True,
                    zero_division=0,  # pyright: ignore[reportArgumentType]
                ),
                "confusion_matrix": confusion_matrix(
                    truth, rule_guesses, labels=list(LABELS)
                ).tolist(),
                "non_other_count": len(non_other),
                "non_other_coverage": len(non_other) / len(rows),
                "non_other_accuracy": (non_other_correct / len(non_other) if non_other else None),
                "errors": [
                    {
                        "id": row.id,
                        "expected": row.label,
                        "predicted": result.label,
                        "reason": result.reason,
                        "matched_rule_ids": [match.rule_id for match in result.matches],
                        "matches": [
                            {
                                "rule_id": match.rule_id,
                                "label": match.label,
                                "text": match.text,
                                "negated": match.negated,
                            }
                            for match in result.matches
                        ],
                    }
                    for row, result in zip(rows, rule_results, strict=True)
                    if row.label != result.label
                ],
                "notes": [
                    "A rule match is not a calibrated probability or policy acceptance.",
                    "non_other_coverage counts rule outputs other than 'other'; it is not "
                    "the model acceptance rate and it is not task completion.",
                    "Negation is detected only in the word directly before a match.",
                ],
            },
        },
        "limitations": [
            "Calibration follows model_metadata.score_kind; it is not a safety guarantee.",
            "Synthetic examples cannot establish real-world accuracy or LLM cost savings.",
            "Accepted intent predictions do not imply that Gate has completed a task.",
            "Keyword rules are hand-written heuristics with adjacent-word negation; "
            "conflicting tasks become 'other'.",
        ],
    }


CALIBRATION_BINS = 10


def _probability_rows(predictions: list[Prediction]) -> list[list[float]]:
    return [[prediction.scores.get(label, 0.0) for label in LABELS] for prediction in predictions]


def calibration_summary(predictions: list[Prediction], truth: list[str]) -> dict[str, Any]:
    """Measure argmax quality and probability calibration, not task completion."""

    if len(predictions) != len(truth):
        raise ValueError("predictions and truth must have the same length")
    if not predictions:
        raise ValueError("predictions must not be empty")
    for prediction in predictions:
        if set(prediction.scores) != set(LABELS):
            raise ValueError("Every prediction must contain all taxonomy scores")
        row = [prediction.scores[label] for label in LABELS]
        if any(not math.isfinite(value) or value < 0 for value in row):
            raise ValueError("Scores must be finite and nonnegative")
        if abs(sum(row) - 1.0) > 1e-6:
            raise ValueError("Scores must sum to 1")
    probabilities = _probability_rows(predictions)
    guesses = [prediction.label for prediction in predictions]
    brier = sum(
        sum(
            (probability - (1.0 if expected == label else 0.0)) ** 2
            for label, probability in zip(LABELS, row, strict=True)
        )
        for row, expected in zip(probabilities, truth, strict=True)
    ) / len(truth)
    weighted_log_loss = float(log_loss(truth, probabilities, labels=list(LABELS)))
    reliability: list[dict[str, Any]] = []
    expected_calibration_error = 0.0
    for index in range(CALIBRATION_BINS):
        lower = index / CALIBRATION_BINS
        upper = (index + 1) / CALIBRATION_BINS
        members = [
            (row, prediction, expected)
            for row, prediction, expected in zip(probabilities, predictions, truth, strict=True)
            if lower <= max(row) < upper
            or (index == CALIBRATION_BINS - 1 and lower <= max(row) <= upper)
        ]
        if not members:
            continue
        confidence = sum(max(row) for row, _, _ in members) / len(members)
        accuracy = sum(prediction.label == expected for _, prediction, expected in members) / len(
            members
        )
        expected_calibration_error += len(members) / len(predictions) * abs(confidence - accuracy)
        reliability.append(
            {
                "lower": lower,
                "upper": upper,
                "count": len(members),
                "mean_confidence": confidence,
                "accuracy": accuracy,
            }
        )
    return {
        "accuracy": sum(guess == expected for guess, expected in zip(guesses, truth, strict=True))
        / len(truth),
        "macro_f1": float(
            f1_score(
                truth,
                guesses,
                labels=list(LABELS),
                average="macro",
                zero_division=0,  # pyright: ignore[reportArgumentType]
            )
        ),
        "brier_score": brier,
        "log_loss": weighted_log_loss,
        "expected_calibration_error": expected_calibration_error,
        "reliability": reliability,
    }


def _is_accepted(prediction: Prediction, min_score: float, min_margin: float) -> bool:
    return (
        prediction.has_features
        and prediction.label in LABELS
        and prediction.label != "other"
        and math.isfinite(prediction.score)
        and math.isfinite(prediction.margin)
        and prediction.score >= min_score
        and prediction.margin >= min_margin
    )


def _threshold_metrics(
    predictions: list[Prediction], truth: list[str], min_score: float, min_margin: float
) -> dict[str, Any]:
    accepted = [
        (prediction, expected)
        for prediction, expected in zip(predictions, truth, strict=True)
        if _is_accepted(prediction, min_score, min_margin)
    ]
    correct = sum(prediction.label == expected for prediction, expected in accepted)
    return {
        "min_score": min_score,
        "min_margin": min_margin,
        "accepted_count": len(accepted),
        "accepted_correct": correct,
        "coverage": len(accepted) / len(truth),
        "accepted_accuracy": correct / len(accepted) if accepted else None,
    }


def select_policy_thresholds(
    predictions: list[Prediction],
    truth: list[str],
    *,
    target_accuracy: float = 0.95,
    target_coverage: float = 0.30,
) -> dict[str, Any]:
    """Select score/margin thresholds on supplied predictions only.

    The primary goal is maximum coverage subject to accepted accuracy. The
    secondary selection maximizes accepted accuracy subject to coverage.
    """

    if len(predictions) != len(truth):
        raise ValueError("predictions and truth must have the same length")
    if not predictions:
        raise ValueError("predictions must not be empty")
    if not 0 <= target_accuracy <= 1 or not 0 <= target_coverage <= 1:
        raise ValueError("targets must be between 0 and 1")
    score_values = sorted(
        {
            0.0,
            *(prediction.score for prediction in predictions if math.isfinite(prediction.score)),
        }
    )
    margin_values = sorted(
        {
            0.0,
            *(prediction.margin for prediction in predictions if math.isfinite(prediction.margin)),
        }
    )
    points: list[dict[str, Any]] = []
    for min_score in score_values:
        for min_margin in margin_values:
            metrics = _threshold_metrics(predictions, truth, min_score, min_margin)
            if metrics["accepted_count"] > 0:
                points.append(metrics)
    if not points:
        return {
            "target_accuracy": target_accuracy,
            "target_coverage": target_coverage,
            "accuracy_target_met": False,
            "goal_met": False,
            "selection_kind": "none",
            "selected": None,
            "coverage_target_selected": None,
            "curve": [],
        }
    meeting_accuracy = [
        point
        for point in points
        if point["accepted_accuracy"] is not None and point["accepted_accuracy"] >= target_accuracy
    ]
    if meeting_accuracy:
        selected = max(
            meeting_accuracy,
            key=lambda point: (
                point["coverage"],
                point["accepted_accuracy"],
                point["min_score"],
                point["min_margin"],
            ),
        )
        selection_kind = "max_coverage_at_target_accuracy"
    else:
        selected = max(
            points,
            key=lambda point: (
                point["accepted_accuracy"],
                point["coverage"],
                point["min_score"],
                point["min_margin"],
            ),
        )
        selection_kind = "best_available_accuracy"
    meeting_coverage = [point for point in points if point["coverage"] >= target_coverage]
    coverage_selected = (
        max(
            meeting_coverage,
            key=lambda point: (
                point["accepted_accuracy"],
                point["coverage"],
                point["min_score"],
                point["min_margin"],
            ),
        )
        if meeting_coverage
        else None
    )
    frontier: list[dict[str, Any]] = []
    best_accuracy = -1.0
    for point in sorted(
        points,
        key=lambda point: (
            point["coverage"],
            point["accepted_accuracy"],
            point["min_score"],
            point["min_margin"],
        ),
        reverse=True,
    ):
        if point["accepted_accuracy"] is not None and point["accepted_accuracy"] > best_accuracy:
            frontier.append(point)
            best_accuracy = point["accepted_accuracy"]
    curve = list(reversed(frontier))
    return {
        "target_accuracy": target_accuracy,
        "target_coverage": target_coverage,
        "accuracy_target_met": bool(meeting_accuracy),
        "goal_met": bool(meeting_accuracy and selected["coverage"] >= target_coverage),
        "selection_kind": selection_kind,
        "selected": selected,
        "coverage_target_selected": coverage_selected,
        "curve": curve,
    }


def compare_calibration(
    directory: Path,
    uncalibrated_model: Path,
    calibrated_model: Path,
    *,
    split: str = "validation",
    target_accuracy: float = 0.95,
    target_coverage: float = 0.30,
) -> dict[str, Any]:
    """Compare uncalibrated and calibrated models with validation-selected thresholds.

    The split is fixed to validation: test is reserved for a frozen protocol and
    must not be used to choose thresholds.
    """

    if split != "validation":
        raise ValueError("Calibration comparison uses the validation split only")
    splits = load_splits(directory)
    train_fingerprint = fingerprint(splits["train"])
    default_policy = Policy()
    models = {
        "uncalibrated": IntentClassifier.load(uncalibrated_model),
        "calibrated": IntentClassifier.load(calibrated_model),
    }
    if models["uncalibrated"].metadata.get("score_kind") != "uncalibrated_probability":
        raise ValueError("The uncalibrated variant must use an uncalibrated model")
    if models["calibrated"].metadata.get("score_kind") == "uncalibrated_probability":
        raise ValueError("The calibrated variant must use a calibrated model")
    if not isinstance(models["calibrated"].metadata.get("calibration"), dict):
        raise ValueError("The calibrated artifact is missing calibration metadata")
    fingerprints = {name: model.metadata.get("train_fingerprint") for name, model in models.items()}
    if any(not isinstance(value, str) or not value for value in fingerprints.values()):
        raise ValueError("Both variants must include a train fingerprint")
    if (
        fingerprints["uncalibrated"] != fingerprints["calibrated"]
        or fingerprints["uncalibrated"] != train_fingerprint
    ):
        raise ValueError("Both variants must be trained on this directory's train split")
    rows = splits[split]
    truth = [row.label for row in rows]
    variants: dict[str, Any] = {}
    for name, model in models.items():
        predictions = [model.predict(row.text) for row in rows]
        summary = calibration_summary(predictions, truth)
        default_metrics = _threshold_metrics(
            predictions, truth, default_policy.min_score, default_policy.min_margin
        )
        selection = select_policy_thresholds(
            predictions,
            truth,
            target_accuracy=target_accuracy,
            target_coverage=target_coverage,
        )
        selected = selection["selected"]
        errors = []
        for row, prediction in zip(rows, predictions, strict=True):
            if row.label == prediction.label:
                continue
            errors.append(
                {
                    "id": row.id,
                    "expected": row.label,
                    "predicted": prediction.label,
                    "score": prediction.score,
                    "margin": prediction.margin,
                    "has_features": prediction.has_features,
                    "accepted_default": _is_accepted(
                        prediction, default_policy.min_score, default_policy.min_margin
                    ),
                    "accepted_selected": _is_accepted(
                        prediction,
                        selected["min_score"] if selected else 1.0,
                        selected["min_margin"] if selected else 1.0,
                    ),
                }
            )
        variants[name] = {
            "model_metadata": model.metadata,
            **summary,
            "default_policy": default_metrics,
            "threshold_selection": selection,
            "accepted_errors": [error for error in errors if error["accepted_selected"]],
            "errors": errors,
        }
    calibrated_goal = bool(variants["calibrated"]["threshold_selection"]["goal_met"])
    uncalibrated_goal = bool(variants["uncalibrated"]["threshold_selection"]["goal_met"])
    calibration_better = bool(
        variants["calibrated"]["brier_score"] <= variants["uncalibrated"]["brier_score"]
        and variants["calibrated"]["log_loss"] <= variants["uncalibrated"]["log_loss"]
        and variants["calibrated"]["expected_calibration_error"]
        <= variants["uncalibrated"]["expected_calibration_error"]
    )
    if calibrated_goal and (calibration_better or not uncalibrated_goal):
        recommended = "calibrated"
    elif uncalibrated_goal:
        recommended = "uncalibrated"
    else:
        recommended = None
    return {
        "scope": "intent classification and probability calibration; not task completion",
        "split": split,
        "count": len(rows),
        "labels": list(LABELS),
        "data_sources": sorted({row.source for row in rows}),
        "split_fingerprint": fingerprint(rows),
        "target": {
            "accepted_accuracy": target_accuracy,
            "coverage": target_coverage,
            "description": "maximize coverage while accepted accuracy meets the target",
        },
        "default_policy": {
            "min_score": default_policy.min_score,
            "min_margin": default_policy.min_margin,
        },
        "variants": variants,
        "goal": {
            "calibrated_met": calibrated_goal,
            "uncalibrated_met": uncalibrated_goal,
            "calibration_metrics_better_for_calibrated": calibration_better,
            "recommended_variant": recommended,
        },
        "calibration_delta": {
            "brier_score": variants["calibrated"]["brier_score"]
            - variants["uncalibrated"]["brier_score"],
            "log_loss": variants["calibrated"]["log_loss"] - variants["uncalibrated"]["log_loss"],
            "expected_calibration_error": variants["calibrated"]["expected_calibration_error"]
            - variants["uncalibrated"]["expected_calibration_error"],
            "accuracy": variants["calibrated"]["accuracy"] - variants["uncalibrated"]["accuracy"],
        },
        "limitations": [
            "Thresholds are selected on the same validation rows reported here; "
            "the accepted accuracy is optimistic, not an independent test.",
            "The validation split has 50 synthetic examples; confidence intervals are wide.",
            "Calibration was fitted on grouped train folds; validation was not used for fitting.",
            "The final test split was not used for fitting, threshold selection or evaluation; "
            "load_splits reads it only for structural validation.",
            "Intent classification and calibration do not imply task completion or LLM savings.",
        ],
    }
