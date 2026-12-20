"""Evaluate intent acceptance separately from task completion."""

import bisect
import math
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from sklearn.metrics import classification_report, confusion_matrix, f1_score, log_loss

from windup_gate.baselines import KEYWORD_RULES_LABELS, RuleResult, classify
from windup_gate.data import Example, fingerprint, load_splits, split_labels
from windup_gate.policy import Policy
from windup_gate.specialists.intent import IntentClassifier
from windup_gate.types import DEFAULT_FALLBACK_LABEL, Prediction

CALIBRATION_BINS = 10


def _require_train_fingerprint(
    splits: dict[str, list[Example]], model: IntentClassifier, *, required: bool
) -> None:
    model_fp = model.metadata.get("train_fingerprint")
    if not isinstance(model_fp, str) or not model_fp:
        if required:
            raise ValueError("Model artifact must include a train fingerprint")
        return
    if model_fp != fingerprint(splits["train"]):
        raise ValueError("Model must be trained on this directory's train split")


def _keyword_baseline_report(
    rows: list[Example],
    truth: list[str],
    labels: list[str],
    classifier: Callable[[str], RuleResult],
    *,
    fallback_label: str,
) -> dict[str, Any]:
    rule_results = [classifier(row.text) for row in rows]
    rule_guesses = [result.label for result in rule_results]
    non_other = [
        (row, result)
        for row, result in zip(rows, rule_results, strict=True)
        if result.label != fallback_label
    ]
    non_other_correct = sum(row.label == result.label for row, result in non_other)
    return {
        "method": "deterministic_keyword_rules",
        "rules_version": rule_results[0].rules_version if rule_results else "custom",
        "count": len(rows),
        "accuracy": sum(
            expected == predicted for expected, predicted in zip(truth, rule_guesses, strict=True)
        )
        / len(rows),
        "macro_f1": float(
            f1_score(
                truth,
                rule_guesses,
                labels=labels,
                average="macro",
                zero_division=0,  # pyright: ignore[reportArgumentType]
            )
        ),
        "classification_report": classification_report(
            truth,
            rule_guesses,
            labels=labels,
            output_dict=True,
            zero_division=0,  # pyright: ignore[reportArgumentType]
        ),
        "confusion_matrix": confusion_matrix(truth, rule_guesses, labels=labels).tolist(),
        "non_other_count": len(non_other),
        "non_other_coverage": len(non_other) / len(rows),
        "non_other_accuracy": non_other_correct / len(non_other) if non_other else None,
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
            "non_other_coverage counts rule outputs other than the fallback label; it is not "
            "the model acceptance rate and it is not task completion.",
            "Negation is detected only in the word directly before a match.",
        ],
    }


def evaluate(
    directory: Path,
    model_path: Path,
    *,
    split: str = "validation",
    min_score: float = 0.6,
    min_margin: float = 0.15,
    fallback_label: str = DEFAULT_FALLBACK_LABEL,
    keyword_classifier: Callable[[str], RuleResult] | None = None,
) -> dict[str, Any]:
    if split not in ("validation", "test"):
        raise ValueError("Evaluation split must be validation or test")
    splits = load_splits(directory)
    labels = list(split_labels(splits))
    policy = Policy(
        min_score=min_score,
        min_margin=min_margin,
        fallback_label=fallback_label,
        allowed_labels=frozenset(labels),
    )
    rows = splits[split]
    model = IntentClassifier.load(model_path)
    if set(model.labels) != set(labels):
        raise ValueError("Model labels do not match the dataset taxonomy")
    _require_train_fingerprint(splits, model, required=False)
    predictions = [model.predict(row.text) for row in rows]
    accepted = [
        (row, prediction)
        for row, prediction in zip(rows, predictions, strict=True)
        if policy.rejection_reason(prediction) is None
    ]
    correct = sum(row.label == prediction.label for row, prediction in accepted)
    truth = [row.label for row in rows]
    guesses = [prediction.label for prediction in predictions]
    majority_label = model.metadata.get("majority_label")
    if not isinstance(majority_label, str):
        majority_label = Counter(row.label for row in splits["train"]).most_common(1)[0][0]
    majority_accuracy = sum(label == majority_label for label in truth) / len(rows)

    active_keyword = keyword_classifier
    if (
        active_keyword is None
        and frozenset(labels) == KEYWORD_RULES_LABELS
        and fallback_label == DEFAULT_FALLBACK_LABEL
    ):
        active_keyword = classify
    keyword_report = (
        _keyword_baseline_report(rows, truth, labels, active_keyword, fallback_label=fallback_label)
        if active_keyword is not None
        else None
    )

    return {
        "scope": "intent classification only; not end-to-end task completion",
        "split": split,
        "count": len(rows),
        "data_sources": sorted({row.source for row in rows}),
        "split_fingerprint": fingerprint(rows),
        "model_metadata": model.metadata,
        "policy": {
            "min_score": min_score,
            "min_margin": min_margin,
            "fallback_label": fallback_label,
        },
        "labels": labels,
        "macro_f1": float(
            f1_score(
                truth,
                guesses,
                labels=labels,
                average="macro",
                zero_division=0,  # pyright: ignore[reportArgumentType]
            )
        ),
        "classification_report": classification_report(
            truth,
            guesses,
            labels=labels,
            output_dict=True,
            # sklearn accepts numeric values here; its current annotation is narrower.
            zero_division=0,  # pyright: ignore[reportArgumentType]
        ),
        "confusion_matrix": confusion_matrix(truth, guesses, labels=labels).tolist(),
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
            "keyword": keyword_report,
        },
        "limitations": [
            "Calibration follows model_metadata.score_kind; it is not a safety guarantee.",
            "Synthetic examples cannot establish real-world accuracy or LLM cost savings.",
            "Accepted intent predictions do not imply that Gate has completed a task.",
            "Keyword rules are hand-written heuristics with adjacent-word negation; "
            "conflicting tasks become 'other' and rules are skipped for custom taxonomies.",
        ],
    }


def calibration_summary(
    predictions: list[Prediction],
    truth: list[str],
    *,
    labels: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Measure argmax quality and probability calibration, not task completion."""

    if len(predictions) != len(truth):
        raise ValueError("predictions and truth must have the same length")
    if not predictions:
        raise ValueError("predictions must not be empty")
    ordered_labels = sorted(labels) if labels is not None else sorted(predictions[0].scores)
    label_set = set(ordered_labels)
    if len(label_set) < 2:
        raise ValueError("Calibration summary requires at least two distinct labels")
    if any(expected not in label_set for expected in truth):
        raise ValueError("truth contains labels outside the evaluation taxonomy")
    for prediction in predictions:
        if set(prediction.scores) != label_set:
            raise ValueError("Every prediction must contain all taxonomy scores")
        row = [prediction.scores[label] for label in ordered_labels]
        if any(not math.isfinite(value) or value < 0 for value in row):
            raise ValueError("Scores must be finite and nonnegative")
        if abs(sum(row) - 1.0) > 1e-6:
            raise ValueError("Scores must sum to 1")
    probabilities = [
        [prediction.scores[label] for label in ordered_labels] for prediction in predictions
    ]
    guesses = [prediction.label for prediction in predictions]
    brier = sum(
        sum(
            (probability - (1.0 if expected == label else 0.0)) ** 2
            for label, probability in zip(ordered_labels, row, strict=True)
        )
        for row, expected in zip(probabilities, truth, strict=True)
    ) / len(truth)
    weighted_log_loss = float(log_loss(truth, probabilities, labels=ordered_labels))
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
                labels=ordered_labels,
                average="macro",
                zero_division=0,  # pyright: ignore[reportArgumentType]
            )
        ),
        "brier_score": brier,
        "log_loss": weighted_log_loss,
        "expected_calibration_error": expected_calibration_error,
        "reliability": reliability,
    }


def _threshold_metrics(
    predictions: list[Prediction], truth: list[str], policy: Policy
) -> dict[str, Any]:
    accepted = [
        (prediction, expected)
        for prediction, expected in zip(predictions, truth, strict=True)
        if policy.rejection_reason(prediction) is None
    ]
    correct = sum(prediction.label == expected for prediction, expected in accepted)
    return {
        "min_score": policy.min_score,
        "min_margin": policy.min_margin,
        "accepted_count": len(accepted),
        "accepted_correct": correct,
        "coverage": len(accepted) / len(truth),
        "accepted_accuracy": correct / len(accepted) if accepted else None,
    }


def _threshold_grid(values: Sequence[float], max_grid: int) -> list[float]:
    unique = sorted({0.0, *values})
    if len(unique) <= max_grid:
        return unique
    step_count = max_grid - 1
    indices = {0, len(unique) - 1}
    for step in range(1, step_count):
        indices.add(round(step * (len(unique) - 1) / step_count))
    return [unique[index] for index in sorted(indices)]


def select_policy_thresholds(
    predictions: list[Prediction],
    truth: list[str],
    *,
    target_accuracy: float = 0.95,
    target_coverage: float = 0.30,
    fallback_label: str = DEFAULT_FALLBACK_LABEL,
    allowed_labels: frozenset[str] | None = None,
    max_grid: int = 100,
) -> dict[str, Any]:
    """Select score/margin thresholds on supplied predictions only.

    Uses a 2D suffix-sum sweep over a bounded threshold grid (exact when unique
    values fit within ``max_grid``, uniformly spaced over sorted unique values
    otherwise; quadratic in ``max_grid`` by design) so selection scales cleanly
    to thousands of predictions.
    """

    if len(predictions) != len(truth):
        raise ValueError("predictions and truth must have the same length")
    if not predictions:
        raise ValueError("predictions must not be empty")
    if not 0 <= target_accuracy <= 1 or not 0 <= target_coverage <= 1:
        raise ValueError("targets must be between 0 and 1")
    if isinstance(max_grid, bool) or not isinstance(max_grid, int) or max_grid < 2:
        raise ValueError("max_grid must be an integer >= 2")

    base_policy = Policy(
        min_score=0.0,
        min_margin=0.0,
        fallback_label=fallback_label,
        allowed_labels=allowed_labels,
    )
    for prediction in predictions:
        if math.isfinite(prediction.score) and not 0.0 <= prediction.score <= 1.0:
            raise ValueError("prediction.score must be between 0 and 1")
        if math.isfinite(prediction.margin) and not 0.0 <= prediction.margin <= 1.0:
            raise ValueError("prediction.margin must be between 0 and 1")

    eligible = [
        (prediction.score, prediction.margin, prediction.label == expected)
        for prediction, expected in zip(predictions, truth, strict=True)
        if base_policy.rejection_reason(prediction) is None
    ]
    if not eligible:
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

    score_grid = _threshold_grid([score for score, _, _ in eligible], max_grid)
    margin_grid = _threshold_grid([margin for _, margin, _ in eligible], max_grid)
    rows_n = len(score_grid)
    cols_n = len(margin_grid)
    total = [[0] * (cols_n + 1) for _ in range(rows_n + 1)]
    correct = [[0] * (cols_n + 1) for _ in range(rows_n + 1)]
    for score, margin, is_correct in eligible:
        row_idx = bisect.bisect_right(score_grid, score) - 1
        col_idx = bisect.bisect_right(margin_grid, margin) - 1
        total[row_idx][col_idx] += 1
        if is_correct:
            correct[row_idx][col_idx] += 1

    total_rows = len(truth)
    points: list[dict[str, Any]] = []
    # Suffix sums: count at (i, j) equals all eligible rows with score >= score_grid[i]
    # and margin >= margin_grid[j].
    for row_idx in range(rows_n - 1, -1, -1):
        for col_idx in range(cols_n - 1, -1, -1):
            count = (
                total[row_idx][col_idx]
                + total[row_idx + 1][col_idx]
                + total[row_idx][col_idx + 1]
                - total[row_idx + 1][col_idx + 1]
            )
            hits = (
                correct[row_idx][col_idx]
                + correct[row_idx + 1][col_idx]
                + correct[row_idx][col_idx + 1]
                - correct[row_idx + 1][col_idx + 1]
            )
            total[row_idx][col_idx] = count
            correct[row_idx][col_idx] = hits
            if count > 0:
                points.append(
                    {
                        "min_score": score_grid[row_idx],
                        "min_margin": margin_grid[col_idx],
                        "accepted_count": count,
                        "accepted_correct": hits,
                        "coverage": count / total_rows,
                        "accepted_accuracy": hits / count,
                    }
                )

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
    fallback_label: str = DEFAULT_FALLBACK_LABEL,
) -> dict[str, Any]:
    """Compare uncalibrated and calibrated models with validation-selected thresholds.

    The split is fixed to validation: test is reserved for a frozen protocol and
    must not be used to choose thresholds.
    """

    if split != "validation":
        raise ValueError("Calibration comparison uses the validation split only")
    splits = load_splits(directory)
    labels = list(split_labels(splits))
    label_set = frozenset(labels)
    default_policy = Policy(fallback_label=fallback_label, allowed_labels=label_set)
    models = {
        "uncalibrated": IntentClassifier.load(uncalibrated_model),
        "calibrated": IntentClassifier.load(calibrated_model),
    }
    if any(frozenset(model.labels) != label_set for model in models.values()):
        raise ValueError("Both variants must match this directory's taxonomy")
    if models["uncalibrated"].metadata.get("score_kind") != "uncalibrated_probability":
        raise ValueError("The uncalibrated variant must use an uncalibrated model")
    if models["calibrated"].metadata.get("score_kind") == "uncalibrated_probability":
        raise ValueError("The calibrated variant must use a calibrated model")
    if not isinstance(models["calibrated"].metadata.get("calibration"), dict):
        raise ValueError("The calibrated artifact is missing calibration metadata")
    for model in models.values():
        _require_train_fingerprint(splits, model, required=True)
    rows = splits[split]
    truth = [row.label for row in rows]
    variants: dict[str, Any] = {}
    for name, model in models.items():
        predictions = [model.predict(row.text) for row in rows]
        summary = calibration_summary(predictions, truth, labels=labels)
        default_metrics = _threshold_metrics(predictions, truth, default_policy)
        selection = select_policy_thresholds(
            predictions,
            truth,
            target_accuracy=target_accuracy,
            target_coverage=target_coverage,
            fallback_label=fallback_label,
            allowed_labels=label_set,
        )
        selected = selection["selected"]
        selected_policy = (
            Policy(
                min_score=selected["min_score"],
                min_margin=selected["min_margin"],
                fallback_label=fallback_label,
                allowed_labels=label_set,
            )
            if selected
            else None
        )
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
                    "accepted_default": default_policy.rejection_reason(prediction) is None,
                    "accepted_selected": (
                        selected_policy is not None
                        and selected_policy.rejection_reason(prediction) is None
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
        "labels": labels,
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
            f"The validation split has {len(rows)} examples; confidence intervals may be wide.",
            "Calibration was fitted on grouped train folds; validation was not used for fitting.",
            "The final test split was not used for fitting, threshold selection or evaluation; "
            "load_splits reads it only for structural validation.",
            "Intent classification and calibration do not imply task completion or LLM savings.",
        ],
    }
