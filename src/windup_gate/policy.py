"""Acceptance thresholds and context budgets are policy, not certainty guarantees."""

import math
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from windup_gate.types import (
    DEFAULT_FALLBACK_LABEL,
    RULE_MATCH_SCORE_KIND,
    ContextItem,
    Prediction,
    SpecialistMode,
)

DEFAULT_ENRICH_MIN_SCORE = 0.4
DEFAULT_ENRICH_MIN_MARGIN = 0.08


def require_unit_float(name: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be finite and between 0 and 1")
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be finite and between 0 and 1") from exc
    if not math.isfinite(number) or not 0 <= number <= 1:
        raise ValueError(f"{name} must be finite and between 0 and 1")


def _require_positive_int(name: str, value: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")


def context_item_chars(item: ContextItem) -> int:
    """Budget size of an item: ``content`` plus the ``source`` and ``path`` header fields.

    A lower bound, not the exact prompt size: ``format_context_block`` also adds the
    fixed header text, ``kind``, line numbers, ``score``, newlines and the fence. Counting
    ``source`` and ``path`` keeps long paths from bypassing ``max_context_chars``.
    """
    return len(item.content) + len(item.source) + len(item.path or "")


@dataclass(frozen=True)
class Policy:
    min_score: float = 0.6
    min_margin: float = 0.15
    enrich_min_score: float | None = None
    enrich_min_margin: float | None = None
    max_chars: int = 20_000
    max_context_chars: int = 12_000
    max_context_items: int = 10
    fallback_label: str = DEFAULT_FALLBACK_LABEL
    allowed_labels: Collection[str] | None = None

    def __post_init__(self) -> None:
        require_unit_float("min_score", self.min_score)
        require_unit_float("min_margin", self.min_margin)
        enrich_score = (
            min(DEFAULT_ENRICH_MIN_SCORE, self.min_score)
            if self.enrich_min_score is None
            else self.enrich_min_score
        )
        enrich_margin = (
            min(DEFAULT_ENRICH_MIN_MARGIN, self.min_margin)
            if self.enrich_min_margin is None
            else self.enrich_min_margin
        )
        require_unit_float("enrich_min_score", enrich_score)
        require_unit_float("enrich_min_margin", enrich_margin)
        if enrich_score > self.min_score:
            raise ValueError("enrich_min_score must be <= min_score")
        if enrich_margin > self.min_margin:
            raise ValueError("enrich_min_margin must be <= min_margin")
        object.__setattr__(self, "enrich_min_score", enrich_score)
        object.__setattr__(self, "enrich_min_margin", enrich_margin)
        for name, value in (
            ("max_chars", self.max_chars),
            ("max_context_chars", self.max_context_chars),
            ("max_context_items", self.max_context_items),
        ):
            _require_positive_int(name, value)
        if not isinstance(self.fallback_label, str) or not self.fallback_label.strip():
            raise ValueError("fallback_label must be a nonempty string")
        if self.allowed_labels is not None:
            if isinstance(self.allowed_labels, (str, bytes)):
                raise ValueError("allowed_labels must be a collection of label strings")
            if not self.allowed_labels or any(
                not isinstance(label, str) or not label.strip() for label in self.allowed_labels
            ):
                raise ValueError("allowed_labels must be a nonempty set of nonempty strings")
            object.__setattr__(self, "allowed_labels", frozenset(self.allowed_labels))

    def rejection_reason(
        self, prediction: Prediction, *, mode: SpecialistMode | None = None
    ) -> str | None:
        if not prediction.has_features:
            return "no_known_features"
        if prediction.label == self.fallback_label:
            return "unsupported_intent"
        if self.allowed_labels is not None and prediction.label not in self.allowed_labels:
            return "unsupported_intent"
        # Rules give no probability: 1.0 is a match, anything else an abstention.
        if prediction.score_kind == RULE_MATCH_SCORE_KIND:
            return None if prediction.score == 1.0 else "unsupported_intent"
        if mode == "enrich":
            min_score = self.min_score if self.enrich_min_score is None else self.enrich_min_score
            min_margin = (
                self.min_margin if self.enrich_min_margin is None else self.enrich_min_margin
            )
        else:
            min_score, min_margin = self.min_score, self.min_margin
        if not math.isfinite(prediction.score) or prediction.score < min_score:
            return "low_confidence"
        if not math.isfinite(prediction.margin) or prediction.margin < min_margin:
            return "ambiguous_intent"
        return None

    def context_rejection_reason(self, items: Sequence[ContextItem]) -> str | None:
        if len(items) > self.max_context_items:
            return "context_too_many_items"
        if sum(context_item_chars(item) for item in items) > self.max_context_chars:
            return "context_budget_exceeded"
        return None
