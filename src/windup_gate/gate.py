"""Gate selects a route; assist, enrich, and fallback never execute an LLM call."""

from collections.abc import Mapping

from windup_gate.policy import Policy
from windup_gate.specialists.base import (
    LocalSpecialist,
    SpecialistInputError,
    SpecialistRuntimeError,
)
from windup_gate.types import Decision, Request, Router


class Gate:
    def __init__(
        self,
        router: Router | None,
        policy: Policy | None = None,
        *,
        specialists: Mapping[str, LocalSpecialist] | None = None,
    ):
        self.router = router
        self.policy = policy or Policy()
        self.specialists: dict[str, LocalSpecialist] = (
            dict(specialists) if specialists is not None else {}
        )

    def analyze(self, request: Request) -> Decision:
        if not request.text.strip():
            return Decision(request, "fallback", "empty_input")
        if len(request.text) > self.policy.max_chars:
            return Decision(request, "fallback", "input_too_long")
        if request.target_text is not None and len(request.target_text) > self.policy.max_chars:
            return Decision(request, "fallback", "target_too_long")
        if request.requires_history:
            return Decision(request, "fallback", "history_required")
        if self.router is None:
            return Decision(request, "fallback", "intent_model_unavailable")

        prediction = self.router.predict(request.text)
        specialist = self.specialists.get(prediction.label)
        mode = specialist.mode if specialist is not None else None
        reason = self.policy.rejection_reason(prediction, mode=mode)
        if reason:
            return Decision(request, "fallback", reason, prediction=prediction)
        if specialist is None:
            return Decision(
                request,
                "assist",
                "intent_accepted",
                handler=prediction.label,
                prediction=prediction,
            )

        ineligible = specialist.can_handle(request)
        if ineligible:
            return Decision(
                request,
                "fallback",
                ineligible,
                handler=specialist.name,
                prediction=prediction,
            )

        try:
            outcome = specialist.run(request)
        except SpecialistInputError as exc:
            return Decision(
                request,
                "fallback",
                str(exc),
                handler=specialist.name,
                prediction=prediction,
            )
        except SpecialistRuntimeError as exc:
            return Decision(
                request,
                "fallback",
                "specialist_unavailable",
                handler=specialist.name,
                prediction=prediction,
                error=str(exc),
            )

        if outcome.mode != specialist.mode:
            return Decision(
                request,
                "fallback",
                "specialist_unavailable",
                handler=specialist.name,
                prediction=prediction,
                error=(
                    f"Specialist {specialist.name!r} returned mode {outcome.mode!r}, "
                    f"expected {specialist.mode!r}"
                ),
            )
        if not outcome.accepted:
            return Decision(
                request,
                "fallback",
                outcome.reason,
                handler=specialist.name,
                prediction=prediction,
            )
        if outcome.mode == "solve":
            return Decision(
                request,
                "local",
                outcome.reason,
                handler=specialist.name,
                prediction=prediction,
                completed=True,
                result=dict(outcome.payload),
            )
        if not outcome.context:
            return Decision(
                request,
                "fallback",
                "empty_context",
                handler=specialist.name,
                prediction=prediction,
            )
        budget_reason = self.policy.context_rejection_reason(outcome.context)
        if budget_reason:
            return Decision(
                request,
                "fallback",
                budget_reason,
                handler=specialist.name,
                prediction=prediction,
            )
        return Decision(
            request,
            "enrich",
            outcome.reason,
            handler=specialist.name,
            prediction=prediction,
            completed=False,
            context=outcome.context,
        )
