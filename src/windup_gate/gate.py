"""Gate selects a route; assist, enrich, and fallback never execute an LLM call."""

import sys
from collections.abc import Mapping
from dataclasses import replace

from windup_gate.policy import Policy
from windup_gate.specialists.base import (
    LocalSpecialist,
    SpecialistInputError,
    SpecialistRuntimeError,
)
from windup_gate.telemetry import TelemetryLogger
from windup_gate.types import Decision, Prediction, Request, Router, SpecialistOutcome


def _specialist_fallback(
    request: Request,
    prediction: Prediction,
    specialist: LocalSpecialist,
    reason: str,
    *,
    error: str | None = None,
) -> Decision:
    return Decision(
        request,
        "fallback",
        reason,
        handler=specialist.name,
        prediction=prediction,
        error=error,
    )


class Gate:
    def __init__(
        self,
        router: Router | None,
        policy: Policy | None = None,
        *,
        specialists: Mapping[str, LocalSpecialist] | None = None,
        telemetry: TelemetryLogger | None = None,
    ):
        """Initialize Gate with a swappable router and intent-label specialist registry.

        ``specialists`` maps router intent labels (e.g. ``"detect_language"``) to
        ``LocalSpecialist`` instances. ``telemetry`` is disabled unless explicitly provided.
        """
        self.router = router
        effective_policy = policy or Policy()
        if effective_policy.allowed_labels is None and router is not None:
            effective_policy = replace(effective_policy, allowed_labels=frozenset(router.labels))
        self.policy = effective_policy
        self.specialists: dict[str, LocalSpecialist] = (
            dict(specialists) if specialists is not None else {}
        )
        self.telemetry = telemetry

    def _precheck(self, request: Request) -> str | None:
        if not request.text.strip():
            return "empty_input"
        if len(request.text) > self.policy.max_chars:
            return "input_too_long"
        if request.target_text is not None and len(request.target_text) > self.policy.max_chars:
            return "target_too_long"
        if request.requires_history:
            return "history_required"
        if self.router is None:
            return "intent_model_unavailable"
        return None

    def _outcome_to_decision(
        self,
        request: Request,
        prediction: Prediction,
        specialist: LocalSpecialist,
        outcome: SpecialistOutcome,
    ) -> Decision:
        if outcome.specialist != specialist.name or outcome.mode != specialist.mode:
            return _specialist_fallback(
                request,
                prediction,
                specialist,
                "specialist_unavailable",
                error=(
                    f"Specialist {specialist.name!r} returned inconsistent outcome "
                    f"({outcome.specialist!r}, mode={outcome.mode!r})"
                ),
            )
        if not outcome.accepted:
            return _specialist_fallback(request, prediction, specialist, outcome.reason)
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
        budget_reason = self.policy.context_rejection_reason(outcome.context)
        if budget_reason:
            return _specialist_fallback(request, prediction, specialist, budget_reason)
        return Decision(
            request,
            "enrich",
            outcome.reason,
            handler=specialist.name,
            prediction=prediction,
            completed=False,
            context=outcome.context,
        )

    def _run_specialist(
        self, request: Request, prediction: Prediction, specialist: LocalSpecialist
    ) -> tuple[Decision, float | None]:
        try:
            ineligible = specialist.can_handle(request)
            if ineligible:
                return _specialist_fallback(request, prediction, specialist, ineligible), None
            outcome = specialist.run(request)
        except SpecialistInputError as exc:
            return _specialist_fallback(request, prediction, specialist, str(exc)), None
        except (SpecialistRuntimeError, ValueError) as exc:
            return (
                _specialist_fallback(
                    request, prediction, specialist, "specialist_unavailable", error=str(exc)
                ),
                None,
            )
        return self._outcome_to_decision(
            request, prediction, specialist, outcome
        ), outcome.latency_ms

    def _record_telemetry(
        self, request: Request, decision: Decision, latency_ms: float | None
    ) -> None:
        if self.telemetry is None:
            return
        try:
            self.telemetry.record(request, decision, latency_ms=latency_ms)
        except (OSError, ValueError, TypeError, UnicodeError) as exc:
            print(f"Telemetry write failed ({type(exc).__name__}): {exc}", file=sys.stderr)

    def _decide(self, request: Request) -> tuple[Decision, float | None]:
        precheck_reason = self._precheck(request)
        if precheck_reason is not None or self.router is None:
            return (
                Decision(request, "fallback", precheck_reason or "intent_model_unavailable"),
                None,
            )

        prediction = self.router.predict(request.text)
        specialist = self.specialists.get(prediction.label)
        mode = specialist.mode if specialist is not None else None
        reason = self.policy.rejection_reason(prediction, mode=mode)
        if reason:
            return Decision(request, "fallback", reason, prediction=prediction), None
        if specialist is None:
            return (
                Decision(
                    request,
                    "assist",
                    "intent_accepted",
                    handler=prediction.label,
                    prediction=prediction,
                ),
                None,
            )
        return self._run_specialist(request, prediction, specialist)

    def analyze(self, request: Request) -> Decision:
        decision, latency_ms = self._decide(request)
        self._record_telemetry(request, decision, latency_ms)
        return decision
