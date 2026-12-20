"""Swappable routers: keyword rules, and rules in front of a model.

A rule hit carries ``score_kind="rule_match"``. Its score and margin of 1.0 mean
"exactly one task matched", not a probability, so ``Policy`` thresholds never
filter it. An abstention scores 0.0 under ``other``; ``Policy`` always rejects
it: ``no_known_features`` without a match, else ``unsupported_intent``.
"""

from dataclasses import replace

from windup_gate.baselines import RULES_VERSION, RuleResult, classify
from windup_gate.types import LEGACY_V1_LABELS, Prediction, Router

_ABSTAINED = "other"


class KeywordRuleRouter:
    labels: tuple[str, ...] = LEGACY_V1_LABELS

    def predict(self, text: str) -> Prediction:
        return self.prediction_for(classify(text))

    def prediction_for(self, result: RuleResult) -> Prediction:
        matched = result.reason == "single_intent"
        value = 1.0 if matched else 0.0
        return Prediction(
            label=result.label,
            score=value,
            margin=value,
            model_version=RULES_VERSION,
            scores={label: value if label == result.label else 0.0 for label in self.labels},
            has_features=bool(result.matches),
            score_kind="rule_match",
        )


class HybridRouter:
    """An unambiguous rule wins; no match or a conflict goes to the model.

    A negated match ("nie tłumacz tego") stays an abstention, because a
    bag-of-words model would likely pick the very task the user ruled out.
    """

    def __init__(self, model: Router, *, model_version: str):
        rules = KeywordRuleRouter()
        if set(model.labels) != set(rules.labels):
            raise ValueError(
                f"Hybrid router requires the same labels as the rules {sorted(rules.labels)}, "
                f"got {sorted(model.labels)}"
            )
        self.rules = rules
        self.model = model
        self.labels = rules.labels
        self.model_version = f"hybrid({RULES_VERSION}+{model_version})"

    def predict(self, text: str) -> Prediction:
        result = classify(text)
        if result.reason in ("no_match", "conflict"):
            prediction = self.model.predict(text)
        else:
            prediction = self.rules.prediction_for(result)
        return replace(prediction, model_version=self.model_version)
