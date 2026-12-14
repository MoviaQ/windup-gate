"""Acceptance thresholds and context budgets are policy, not certainty guarantees."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from windup_gate.types import LABELS, ContextItem, Prediction, SpecialistMode


def _require_unit_float(name: str, value: float) -> None:
    if isinstance(value, bool) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"{name} must be finite and between 0 and 1")


def _require_positive_int(name: str, value: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")


@dataclass(frozen=True)
class Policy:
    min_score: float = 0.6
    min_margin: float = 0.15
    enrich_min_score: float = 0.4
    enrich_min_margin: float = 0.08
    max_chars: int = 20_000
    max_context_chars: int = 12_000
    max_context_items: int = 10

    def __post_init__(self) -> None:
        for name, value in (
            ("min_score", self.min_score),
            ("min_margin", self.min_margin),
            ("enrich_min_score", self.enrich_min_score),
            ("enrich_min_margin", self.enrich_min_margin),
        ):
            _require_unit_float(name, value)
        for name, value in (
            ("max_chars", self.max_chars),
            ("max_context_chars", self.max_context_chars),
            ("max_context_items", self.max_context_items),
        ):
            _require_positive_int(name, value)

    def thresholds_for(self, mode: SpecialistMode | None = None) -> tuple[float, float]:
        if mode == "enrich":
            return self.enrich_min_score, self.enrich_min_margin
        return self.min_score, self.min_margin

    def rejection_reason(
        self, prediction: Prediction, *, mode: SpecialistMode | None = None
    ) -> str | None:
        if not prediction.has_features:
            return "no_known_features"
        if prediction.label not in LABELS or prediction.label == "other":
            return "unsupported_intent"
        min_score, min_margin = self.thresholds_for(mode)
        if not math.isfinite(prediction.score) or prediction.score < min_score:
            return "low_confidence"
        if not math.isfinite(prediction.margin) or prediction.margin < min_margin:
            return "ambiguous_intent"
        return None

    def context_rejection_reason(self, items: Sequence[ContextItem]) -> str | None:
        if len(items) > self.max_context_items:
            return "context_too_many_items"
        if sum(len(item.content) for item in items) > self.max_context_chars:
            return "context_budget_exceeded"
        return None
