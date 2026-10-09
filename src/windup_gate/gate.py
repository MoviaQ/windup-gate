"""Gate selects a route; assist and fallback never execute an LLM call."""

from windup_gate.policy import Policy
from windup_gate.types import Decision, Request, Specialist


class Gate:
    def __init__(self, intent: Specialist | None, policy: Policy | None = None):
        self.intent = intent
        self.policy = policy or Policy()

    def analyze(self, request: Request) -> Decision:
        if not request.text.strip():
            return Decision(request, "fallback", "empty_input")
        if len(request.text) > self.policy.max_chars:
            return Decision(request, "fallback", "input_too_long")
        if request.requires_history:
            return Decision(request, "fallback", "history_required")
        if self.intent is None:
            return Decision(request, "fallback", "intent_model_unavailable")

        prediction = self.intent.predict(request.text)
        reason = self.policy.rejection_reason(prediction)
        if reason:
            return Decision(request, "fallback", reason, prediction=prediction)
        if prediction.label == "detect_language":
            reason = (
                "missing_target_text"
                if not request.target_text or not request.target_text.strip()
                else "language_specialist_unavailable"
            )
            return Decision(request, "fallback", reason, prediction=prediction)
        return Decision(
            request, "assist", "intent_accepted", handler=prediction.label, prediction=prediction
        )
