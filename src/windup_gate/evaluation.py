"""Evaluate intent acceptance separately from task completion."""

from pathlib import Path
from typing import Any

from sklearn.metrics import classification_report, confusion_matrix, f1_score

from windup_gate.baselines import RULES_VERSION, classify
from windup_gate.data import fingerprint, load_splits
from windup_gate.policy import Policy
from windup_gate.specialists.intent import IntentClassifier
from windup_gate.types import LABELS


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
    rows = load_splits(directory)[split]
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
    majority_label = model.metadata["majority_label"]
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
            "Scores are uncalibrated; thresholds are illustrative, not a safety guarantee.",
            "Synthetic examples cannot establish real-world accuracy or LLM cost savings.",
            "Accepted intent predictions do not imply that Gate has completed a task.",
            "Keyword rules are hand-written heuristics with adjacent-word negation; "
            "conflicting tasks become 'other'.",
        ],
    }
