"""Small, serializable contracts shared by routers, specialists, and consumers."""

import math
from collections.abc import Mapping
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


def serialize_request(request: Request) -> dict[str, Any]:
    """Convert a Request (including Path fields) into a JSON-serializable dict."""
    return _json_ready(asdict(request))


def serialize_decision(decision: Decision) -> dict[str, Any]:
    """Convert a Decision (including Path fields) into a JSON-serializable dict."""
    return _json_ready(asdict(decision))


def _require_optional_int(field_name: str, value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer or null")
    return value


def _require_number(field_name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a number")
    return float(value)


_ROUTES: dict[str, Route] = {
    "local": "local",
    "enrich": "enrich",
    "assist": "assist",
    "fallback": "fallback",
}
_CONTEXT_KINDS: dict[str, ContextKind] = {
    "file_slice": "file_slice",
    "file_path": "file_path",
    "tool_hint": "tool_hint",
    "note": "note",
}


def deserialize_decision(payload: Mapping[str, Any], request: Request) -> Decision:
    """Reconstruct and validate a Decision from daemon JSON, keeping original Request."""
    if not isinstance(payload, Mapping):
        raise ValueError("Decision payload must be a JSON object")
    raw_route = payload.get("route")
    route = _ROUTES.get(raw_route) if isinstance(raw_route, str) else None
    if route is None:
        raise ValueError(f"Invalid route: {raw_route!r}")
    reason = payload.get("reason")
    if not isinstance(reason, str) or not reason:
        raise ValueError("Decision reason must be a nonempty string")
    handler = payload.get("handler")
    if handler is not None and not isinstance(handler, str):
        raise ValueError("Decision handler must be a string or null")
    completed = payload.get("completed", False)
    if not isinstance(completed, bool):
        raise ValueError("Decision completed must be a boolean")
    error = payload.get("error")
    if error is not None and not isinstance(error, str):
        raise ValueError("Decision error must be a string or null")
    result = payload.get("result")
    if result is not None and not isinstance(result, dict):
        raise ValueError("Decision result must be an object or null")

    raw_pred = payload.get("prediction")
    prediction: Prediction | None = None
    if raw_pred is not None:
        if not isinstance(raw_pred, Mapping):
            raise ValueError("Decision prediction must be an object or null")
        raw_scores = raw_pred.get("scores")
        if not isinstance(raw_scores, Mapping) or any(
            not isinstance(k, str) or isinstance(v, bool) or not isinstance(v, (int, float))
            for k, v in raw_scores.items()
        ):
            raise ValueError("Prediction scores must map strings to numbers")
        has_features = raw_pred.get("has_features", True)
        if not isinstance(has_features, bool):
            raise ValueError("Prediction has_features must be a boolean")
        prediction = Prediction(
            label=str(raw_pred["label"]),
            score=_require_number("prediction.score", raw_pred["score"]),
            margin=_require_number("prediction.margin", raw_pred["margin"]),
            model_version=str(raw_pred["model_version"]),
            scores={k: float(v) for k, v in raw_scores.items()},
            has_features=has_features,
            score_kind=str(raw_pred.get("score_kind", "uncalibrated_probability")),
        )

    raw_context = payload.get("context", [])
    if not isinstance(raw_context, list):
        raise ValueError("Decision context must be a list")
    context_items: list[ContextItem] = []
    for item in raw_context:
        if not isinstance(item, Mapping):
            raise ValueError("Each context item must be an object")
        raw_kind = item.get("kind")
        kind = _CONTEXT_KINDS.get(raw_kind) if isinstance(raw_kind, str) else None
        if kind is None:
            raise ValueError(f"Invalid context item kind: {raw_kind!r}")
        raw_score = item.get("score")
        context_items.append(
            ContextItem(
                kind=kind,
                source=str(item["source"]),
                path=None if item.get("path") is None else str(item["path"]),
                start_line=_require_optional_int("context.start_line", item.get("start_line")),
                end_line=_require_optional_int("context.end_line", item.get("end_line")),
                content=str(item.get("content", "")),
                score=None if raw_score is None else _require_number("context.score", raw_score),
            )
        )

    return Decision(
        request=request,
        route=route,
        reason=reason,
        handler=handler,
        prediction=prediction,
        completed=completed,
        result=dict(result) if result is not None else None,
        context=tuple(context_items),
        error=error,
    )
