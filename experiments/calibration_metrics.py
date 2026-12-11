"""Threshold evaluation for the WG-010 calibration experiment.

Pure functions plus acceptance/grid helpers built on the existing Policy.
No I/O, no fitting, never touches the frozen final test split.
"""

from windup_gate.policy import Policy
from windup_gate.types import LABELS, Prediction

GRID_SCORES = [round(i * 0.05, 2) for i in range(21)]
GRID_MARGINS = [round(i * 0.05, 2) for i in range(21)]
TARGET_ACCURACY = 0.95
TARGET_COVERAGE = 0.30
MIN_ACCEPTED = 15


def brier_score(probas, true_indices) -> float:
    """Multiclass Brier: mean over rows of sum_c (p_c - onehot_c)^2."""
    probas = [list(row) for row in probas]
    total = 0.0
    for row, true_idx in zip(probas, true_indices, strict=True):
        for column, proba in enumerate(row):
            target = 1.0 if column == true_idx else 0.0
            total += (float(proba) - target) ** 2
    return total / len(probas) if probas else 0.0


def expected_calibration_error(max_probs, correct, n_bins: int = 10) -> dict:
    """ECE over max-probability with equal-width bins; last bin includes 1.0."""
    max_probs = [float(p) for p in max_probs]
    correct = [bool(c) for c in correct]
    bins = []
    weighted = 0.0
    total = len(max_probs)
    for index in range(n_bins):
        low = index / n_bins
        high = (index + 1) / n_bins
        members = [
            (p, c)
            for p, c in zip(max_probs, correct, strict=True)
            if (p >= low and (p < high or (index == n_bins - 1 and p <= 1.0))) and p >= 0.0
        ]
        # Rows below 0 or above 1 fall outside; they must not exist from probas.
        if not members:
            continue
        count = len(members)
        accuracy = sum(1 for _, c in members if c) / count
        confidence = sum(p for p, _ in members) / count
        weighted += (count / total) * abs(accuracy - confidence) if total else 0.0
        bins.append(
            {
                "low": low,
                "high": high,
                "count": count,
                "accuracy": accuracy,
                "confidence": confidence,
            }
        )
    return {"ece": weighted, "bins": bins, "n_bins": n_bins, "total": total}


def select_thresholds(grid, *, total: int) -> dict:
    """Pick max coverage, then max accepted accuracy, then higher thresholds.

    Counts are compared as integers (no rounding). Infeasible grids return
    selected_thresholds=None instead of the closest miss.
    """
    feasible = []
    for entry in grid:
        accepted = int(entry["accepted_count"])
        correct = int(entry["accepted_correct"])
        if accepted <= 0:
            continue
        if accepted < MIN_ACCEPTED:
            continue
        if accepted * 10 < 3 * total:  # coverage >= 30% on counts
            continue
        if correct * 100 < 95 * accepted:  # accuracy >= 95% on counts
            continue
        feasible.append(entry)
    if not feasible:
        return {"status": "infeasible", "selected_thresholds": None}
    feasible.sort(
        key=lambda e: (
            e["accepted_count"] / total,
            e["accepted_correct"] / e["accepted_count"],
            e["min_score"],
            e["min_margin"],
        ),
        reverse=True,
    )
    best = feasible[0]
    return {
        "status": "feasible",
        "selected_thresholds": {"min_score": best["min_score"], "min_margin": best["min_margin"]},
    }


def frontier_curve(grid) -> list[dict]:
    """Pareto frontier: for growing acceptance keep the best correct count."""
    by_accepted: dict[int, int] = {}
    for entry in grid:
        accepted = int(entry["accepted_count"])
        correct = int(entry["accepted_correct"])
        if accepted not in by_accepted or correct > by_accepted[accepted]:
            by_accepted[accepted] = correct
    frontier = []
    running_best = -1
    for accepted in sorted(by_accepted):
        correct = by_accepted[accepted]
        if correct > running_best:
            running_best = correct
            frontier.append(
                {
                    "accepted_count": accepted,
                    "accepted_correct": correct,
                    "accepted_wrong": accepted - correct,
                }
            )
    return frontier


def build_row_predictions(probas, ids, expected, model_version, score_kind, has_features):
    """Map LABELS-ordered probability rows to prediction dicts."""
    rows = []
    for i in range(len(ids)):
        scores = {label: float(probas[i, j]) for j, label in enumerate(LABELS)}
        ranked = sorted(scores, key=lambda label: scores[label], reverse=True)
        rows.append(
            {
                "id": ids[i],
                "expected": expected[i],
                "predicted": ranked[0],
                "scores": scores,
                "score": scores[ranked[0]],
                "margin": scores[ranked[0]] - scores[ranked[1]],
                "has_features": bool(has_features[i]),
                "model_version": model_version,
                "score_kind": score_kind,
            }
        )
    return rows


def acceptance_flags(rows, min_score: float, min_margin: float) -> list[bool]:
    """Acceptance via the existing Policy; other and featureless are rejected."""
    policy = Policy(min_score=min_score, min_margin=min_margin)
    flags = []
    for row in rows:
        prediction = Prediction(
            label=row["predicted"],
            score=row["score"],
            margin=row["margin"],
            model_version=row["model_version"],
            scores=row["scores"],
            has_features=row["has_features"],
            score_kind=row["score_kind"],
        )
        flags.append(policy.rejection_reason(prediction) is None)
    return flags


def grid_results(rows, total: int) -> list[dict]:
    """Full 441-point threshold grid with counts (no rounding in selection)."""
    grid = []
    for min_score in GRID_SCORES:
        for min_margin in GRID_MARGINS:
            flags = acceptance_flags(rows, min_score, min_margin)
            count = sum(1 for flag in flags if flag)
            correct = sum(
                1
                for row, flag in zip(rows, flags, strict=True)
                if flag and row["predicted"] == row["expected"]
            )
            grid.append(
                {
                    "min_score": min_score,
                    "min_margin": min_margin,
                    "accepted_count": count,
                    "accepted_correct": correct,
                    "accepted_accuracy": (correct / count) if count else None,
                    "coverage": count / total,
                }
            )
    return grid
