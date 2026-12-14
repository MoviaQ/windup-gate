"""Small, serializable contracts shared by routers, specialists, and consumers."""

import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol

DEFAULT_FALLBACK_LABEL = "other"
LEGACY_V1_LABELS = ("code_help", "detect_language", "other", "summarize", "translate")
TFIDF_ARTIFACT_KIND = "tfidf_intent"
EMBEDDING_ARTIFACT_KIND = "embedding_intent"

Route = Literal["local", "enrich", "assist", "fallback"]
SpecialistMode = Literal["solve", "enrich"]
ContextKind = Literal["file_slice", "file_path", "tool_hint", "note"]


@dataclass(frozen=True)
class Request:
    text: str
    target_text: str | None = None
    requires_history: bool = False
    workspace: Path | None = None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Prediction:
    label: str
    score: float
    margin: float
    model_version: str
    scores: dict[str, float]
    has_features: bool = True
    score_kind: str = "uncalibrated_probability"


class Router(Protocol):
    @property
    def labels(self) -> tuple[str, ...]: ...

    def predict(self, text: str) -> Prediction: ...


@dataclass(frozen=True)
class ContextItem:
    kind: ContextKind
    source: str
    path: str | None = None
    start_line: int | None = None
    end_line: int | None = None
    content: str = ""
    score: float | None = None

    def __post_init__(self) -> None:
        if not self.source.strip():
            raise ValueError("ContextItem.source must be nonempty")
        if self.start_line is not None and self.start_line < 1:
            raise ValueError("ContextItem.start_line must be >= 1")
        if self.end_line is not None and self.end_line < 1:
            raise ValueError("ContextItem.end_line must be >= 1")
        if (
            self.start_line is not None
            and self.end_line is not None
            and self.end_line < self.start_line
        ):
            raise ValueError("ContextItem.end_line must be >= start_line")
        if self.score is not None and (
            isinstance(self.score, bool) or not math.isfinite(self.score)
        ):
            raise ValueError("ContextItem.score must be finite")


@dataclass(frozen=True)
class SpecialistOutcome:
    specialist: str
    mode: SpecialistMode
    accepted: bool
    reason: str
    model_version: str
    payload: dict[str, Any] = field(default_factory=dict)
    context: tuple[ContextItem, ...] = ()
    latency_ms: float | None = None

    def __post_init__(self) -> None:
        if not self.specialist.strip():
            raise ValueError("SpecialistOutcome.specialist must be nonempty")
        if not self.reason.strip():
            raise ValueError("SpecialistOutcome.reason must be nonempty")
        if self.latency_ms is not None and (
            isinstance(self.latency_ms, bool)
            or not math.isfinite(self.latency_ms)
            or self.latency_ms < 0
        ):
            raise ValueError("SpecialistOutcome.latency_ms must be finite and nonnegative")
        if not self.accepted:
            if self.payload or self.context:
                raise ValueError("Rejected SpecialistOutcome must not carry payload or context")
            return
        if self.mode == "solve":
            if not self.payload or self.context:
                raise ValueError("Accepted solve outcome requires nonempty payload and no context")
        elif not self.context or self.payload:
            raise ValueError("Accepted enrich outcome requires nonempty context and no payload")


@dataclass(frozen=True)
class LanguagePrediction:
    language: str
    best_language: str
    confidence: float
    margin: float
    uncertain: bool
    calibrated: bool
    model_version: str
    score_kind: str = "upstream_calibrated_probability"


@dataclass(frozen=True)
class Decision:
    request: Request
    route: Route
    reason: str
    handler: str | None = None
    prediction: Prediction | None = None
    completed: bool = False
    result: dict[str, Any] | None = None
    context: tuple[ContextItem, ...] = ()
    error: str | None = None

    def __post_init__(self) -> None:
        if self.completed != (self.route == "local"):
            raise ValueError("completed=True is required iff route='local'")
        if self.route != "local" and self.result is not None:
            raise ValueError("result is only valid for route='local'")
        if self.route != "enrich" and self.context:
            raise ValueError("context is only valid for route='enrich'")


def _json_ready(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_ready(item) for item in value]
    return value


def serialize_decision(decision: Decision) -> dict[str, Any]:
    """Convert a Decision (including Path fields) into a JSON-serializable dict."""
    return _json_ready(asdict(decision))
