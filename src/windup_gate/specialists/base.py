"""Protocol and shared exceptions for local execution and enrichment specialists."""

from typing import Protocol

from windup_gate.types import Request, SpecialistMode, SpecialistOutcome


class SpecialistError(ValueError):
    """Base error raised by a local specialist."""


class SpecialistInputError(SpecialistError):
    """Input cannot be processed safely without truncation or guessing."""


class SpecialistRuntimeError(SpecialistError):
    """Missing weights/dependencies, invalid upstream output, or runtime failure."""


class LocalSpecialist(Protocol):
    name: str
    mode: SpecialistMode

    def can_handle(self, request: Request) -> str | None:
        """Return None when eligible, or an explicit fallback reason code."""
        ...

    def run(self, request: Request) -> SpecialistOutcome:
        """Lazily load resources and execute or abstain explicitly."""
        ...
