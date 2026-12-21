"""Swappable routers: keyword rules, and rules in front of a model.

A rule hit carries ``score_kind="rule_match"``. Its score and margin of 1.0 mean
"exactly one task matched", not a probability, so ``Policy`` skips its thresholds
(label checks still apply). An abstention scores 0.0 under ``other``; ``Policy`` always rejects
it: ``no_known_features`` without a match, else ``unsupported_intent``.
"""

from dataclasses import replace
from typing import Literal, assert_never

from windup_gate.baselines import RULES_VERSION, RuleReason, RuleResult, classify
from windup_gate.types import LEGACY_V1_LABELS, RULE_MATCH_SCORE_KIND, Prediction, Router

_Verdict = Literal["match", "abstain", "delegate"]


def _verdict(reason: RuleReason) -> _Verdict:
    """What a rule result means; a negation is never delegated to a model."""
    match reason:
        case "single_intent":
            return "match"
        case "negated_match" | "unknown_label":
            return "abstain"
        case "no_match" | "conflict":
            return "delegate"
        case _:
            assert_never(reason)


class KeywordRuleRouter:
    labels: tuple[str, ...] = LEGACY_V1_LABELS
    model_version: str = RULES_VERSION

    def predict(self, text: str) -> Prediction:
        return self.prediction_for(classify(text))

    def prediction_for(self, result: RuleResult) -> Prediction:
        value = 1.0 if _verdict(result.reason) == "match" else 0.0
        return Prediction(
            label=result.label,
            score=value,
            margin=value,
            model_version=self.model_version,
            scores={label: value if label == result.label else 0.0 for label in self.labels},
            has_features=bool(result.matches),
            score_kind=RULE_MATCH_SCORE_KIND,
        )


class HybridRouter:
    """An unambiguous rule wins; no match or a conflict goes to the model.

    A negated match ("nie tłumacz tego") stays an abstention, because a
    bag-of-words model would likely pick the very task the user ruled out.
    """

    def __init__(self, model: Router):
        rules = KeywordRuleRouter()
        if set(model.labels) != set(rules.labels):
            raise ValueError(
                f"Hybrid router requires the same labels as the rules {sorted(rules.labels)}, "
                f"got {sorted(model.labels)}"
            )
        self.rules = rules
        self.model = model
        self.labels = rules.labels
        self.model_version = f"hybrid({rules.model_version}+{model.model_version})"

    def predict(self, text: str) -> Prediction:
        result = classify(text)
        if _verdict(result.reason) == "delegate":
            prediction = self.model.predict(text)
        else:
            prediction = self.rules.prediction_for(result)
        return replace(prediction, model_version=self.model_version)
