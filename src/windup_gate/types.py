"""Small, serializable contracts shared by routers, specialists, and consumers."""

import math
from collections.abc import Mapping
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

DEFAULT_FALLBACK_LABEL = "other"
LEGACY_V1_LABELS = ("code_help", "detect_language", "other", "summarize", "translate")
TFIDF_ARTIFACT_KIND = "tfidf_intent"
EMBEDDING_ARTIFACT_KIND = "embedding_intent"
RULE_MATCH_SCORE_KIND = "rule_match"

# Maximum nesting depth allowed in wire JSON (objects + arrays combined).
# json.loads can parse much deeper structures, but recursive serializers
# (e.g. _json_ready) would hit RecursionError around depth ~1000.
MAX_WIRE_JSON_DEPTH = 100

Route = Literal["local", "enrich", "assist", "fallback"]
SpecialistMode = Literal["solve", "enrich"]
ContextKind = Literal["file_slice", "file_path", "tool_hint", "note"]
RouterKind = Literal["tfidf", "rules", "hybrid"]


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

    @property
    def model_version(self) -> str: ...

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
    """Convert dataclasses, Path to str, and rebuild containers iteratively.

    Handles nested dataclasses (e.g. Decision.request) without RecursionError,
    unlike dataclasses.asdict() which recurses.
    """

    def _normalize(item: Any) -> Any:
        """Convert a single value: dataclass→dict, Path→str, else unchanged."""
        if is_dataclass(item) and not isinstance(item, type):
            return {f.name: getattr(item, f.name) for f in fields(item)}
        if isinstance(item, Path):
            return str(item)
        return item

    # Fast path: scalar or already-JSON-safe value.
    normalized = _normalize(value)
    if not isinstance(normalized, (dict, list, tuple)):
        return normalized

    # Iterative traversal: build children first, then assemble parents.
    root_is_dict = isinstance(normalized, dict)
    root: dict[str, Any] | list[Any] = {} if root_is_dict else []
    stack: list[tuple[Any, Any]] = [(normalized, root)]
    while stack:
        src, dst = stack.pop()
        if isinstance(src, dict):
            for key, item in src.items():
                str_key = str(key)
                norm = _normalize(item)
                if isinstance(norm, (dict, list, tuple)):
                    child: dict[str, Any] | list[Any] = {} if isinstance(norm, dict) else []
                    dst[str_key] = child
                    stack.append((norm, child))
                else:
                    dst[str_key] = norm
        else:  # list or tuple
            for item in src:
                norm = _normalize(item)
                if isinstance(norm, (dict, list, tuple)):
                    child = {} if isinstance(norm, dict) else []
                    dst.append(child)
                    stack.append((norm, child))
                else:
                    dst.append(norm)
    return root


def check_wire_json_depth(value: Any, *, max_depth: int = MAX_WIRE_JSON_DEPTH) -> None:
    """Reject JSON structures nested deeper than max_depth (iterative, no RecursionError)."""
    if max_depth < 1:
        raise ValueError("max_depth must be >= 1")
    # Each entry: (value, current_depth).depth 1 = top-level object/array.
    stack: list[tuple[Any, int]] = [(value, 1)]
    while stack:
        current, depth = stack.pop()
        if depth > max_depth:
            raise ValueError(
                f"JSON nesting depth exceeds {max_depth}; the structure is too deeply nested"
            )
        if isinstance(current, Mapping):
            stack.extend((item, depth + 1) for item in current.values())
        elif isinstance(current, (list, tuple)):
            stack.extend((item, depth + 1) for item in current)


def has_lone_surrogate(text: str) -> bool:
    """Return True when text contains a UTF-16 lone surrogate (not UTF-8 encodable)."""
    try:
        text.encode("utf-8")
        return False
    except UnicodeEncodeError:
        return True


def check_wire_json_no_surrogates(value: Any) -> None:
    """Reject any string (keys or values) containing a lone surrogate, iteratively."""
    stack: list[Any] = [value]
    while stack:
        current = stack.pop()
        if isinstance(current, str):
            if has_lone_surrogate(current):
                raise ValueError("Wire JSON contains a lone surrogate (invalid UTF-16)")
        elif isinstance(current, Mapping):
            for key, item in current.items():
                if isinstance(key, str) and has_lone_surrogate(key):
                    raise ValueError("Wire JSON key contains a lone surrogate (invalid UTF-16)")
                stack.append(item)
        elif isinstance(current, (list, tuple)):
            stack.extend(current)


def serialize_request(request: Request) -> dict[str, Any]:
    """Convert a Request (including Path fields) into a JSON-serializable dict."""
    return _json_ready(request)


def serialize_decision(decision: Decision) -> dict[str, Any]:
    """Convert a Decision (including Path fields) into a JSON-serializable dict."""
    return _json_ready(decision)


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
_REQUEST_FIELD_NAMES = frozenset(f.name for f in fields(Request))
_PREDICTION_FIELD_NAMES = frozenset(f.name for f in fields(Prediction))
_CONTEXT_ITEM_FIELD_NAMES = frozenset(f.name for f in fields(ContextItem))
_DECISION_FIELD_NAMES = frozenset(f.name for f in fields(Decision))


def _require_str(field_name: str, value: Any, *, allow_empty: bool = True) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string")
    if not allow_empty and not value.strip():
        raise ValueError(f"{field_name} must be a nonempty string")
    if has_lone_surrogate(value):
        raise ValueError(f"{field_name} contains a lone surrogate (invalid UTF-16)")
    return value


def _require_optional_str(field_name: str, value: Any, *, allow_empty: bool = True) -> str | None:
    if value is None:
        return None
    return _require_str(field_name, value, allow_empty=allow_empty)


def _require_bool(field_name: str, value: Any) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{field_name} must be a boolean")
    return value


def _require_optional_int(field_name: str, value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer or null")
    return value


def _require_finite_number(field_name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a finite number")
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError(f"{field_name} must be a finite number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{field_name} must be a finite number")
    return number


def _check_keys(
    name: str,
    payload: Mapping[str, Any],
    allowed: frozenset[str],
    required: frozenset[str] = frozenset(),
) -> None:
    keys = set(payload)
    unknown = keys - allowed
    if unknown:
        raise ValueError(f"Unknown fields in {name}: {sorted(unknown)}")
    missing = required - keys
    if missing:
        raise ValueError(f"Missing required fields in {name}: {sorted(missing)}")


def deserialize_request(payload: Any, *, require_absolute_workspace: bool = False) -> Request:
    """Validate and construct a Request from a wire JSON object."""
    if not isinstance(payload, Mapping):
        raise ValueError("Request body must be a JSON object")
    _check_keys("Request", payload, _REQUEST_FIELD_NAMES, frozenset({"text"}))
    text = _require_str("Request.text", payload["text"])
    target_text = _require_optional_str("Request.target_text", payload.get("target_text"))
    requires_history = _require_bool(
        "Request.requires_history", payload.get("requires_history", False)
    )
    raw_workspace = _require_optional_str(
        "Request.workspace", payload.get("workspace"), allow_empty=False
    )
    workspace: Path | None = None
    if raw_workspace is not None:
        workspace = Path(raw_workspace)
        if require_absolute_workspace and not workspace.is_absolute():
            raise ValueError("Request.workspace must be an absolute path")
    extra = payload.get("extra", {})
    if not isinstance(extra, dict):
        raise ValueError("Request.extra must be an object")
    check_wire_json_depth(extra)
    check_wire_json_no_surrogates(extra)
    return Request(
        text=text,
        target_text=target_text,
        requires_history=requires_history,
        workspace=workspace,
        extra=dict(extra),
    )


def _parse_prediction(raw_pred: Any) -> Prediction | None:
    if raw_pred is None:
        return None
    if not isinstance(raw_pred, Mapping):
        raise ValueError("Decision.prediction must be an object or null")
    _check_keys("Prediction", raw_pred, _PREDICTION_FIELD_NAMES, _PREDICTION_FIELD_NAMES)
    raw_scores = raw_pred["scores"]
    if not isinstance(raw_scores, Mapping):
        raise ValueError("Prediction.scores must be an object")
    scores: dict[str, float] = {}
    for key, value in raw_scores.items():
        if not isinstance(key, str):
            raise ValueError("Prediction.scores keys must be strings")
        scores[key] = _require_finite_number(f"Prediction.scores[{key!r}]", value)
    return Prediction(
        label=_require_str("Prediction.label", raw_pred["label"], allow_empty=False),
        score=_require_finite_number("Prediction.score", raw_pred["score"]),
        margin=_require_finite_number("Prediction.margin", raw_pred["margin"]),
        model_version=_require_str(
            "Prediction.model_version", raw_pred["model_version"], allow_empty=False
        ),
        scores=scores,
        has_features=_require_bool("Prediction.has_features", raw_pred["has_features"]),
        score_kind=_require_str("Prediction.score_kind", raw_pred["score_kind"], allow_empty=False),
    )


def _parse_context_item(item: Any) -> ContextItem:
    if not isinstance(item, Mapping):
        raise ValueError("Each context item must be an object")
    _check_keys("ContextItem", item, _CONTEXT_ITEM_FIELD_NAMES, _CONTEXT_ITEM_FIELD_NAMES)
    raw_kind = item["kind"]
    kind = _CONTEXT_KINDS.get(raw_kind) if isinstance(raw_kind, str) else None
    if kind is None:
        raise ValueError(f"Invalid context item kind: {raw_kind!r}")
    raw_score = item["score"]
    return ContextItem(
        kind=kind,
        source=_require_str("ContextItem.source", item["source"], allow_empty=False),
        path=_require_optional_str("ContextItem.path", item["path"]),
        start_line=_require_optional_int("ContextItem.start_line", item["start_line"]),
        end_line=_require_optional_int("ContextItem.end_line", item["end_line"]),
        content=_require_str("ContextItem.content", item["content"]),
        score=(
            None if raw_score is None else _require_finite_number("ContextItem.score", raw_score)
        ),
    )


def deserialize_decision(payload: Any, request: Request) -> Decision:
    """Reconstruct and strictly validate a Decision from daemon JSON, keeping original Request."""
    if not isinstance(payload, Mapping):
        raise ValueError("Decision payload must be a JSON object")
    _check_keys(
        "Decision",
        payload,
        _DECISION_FIELD_NAMES,
        _DECISION_FIELD_NAMES - {"request"},
    )
    raw_route = payload["route"]
    route = _ROUTES.get(raw_route) if isinstance(raw_route, str) else None
    if route is None:
        raise ValueError(f"Invalid route: {raw_route!r}")
    reason = _require_str("Decision.reason", payload["reason"], allow_empty=False)
    handler = _require_optional_str("Decision.handler", payload["handler"])
    completed = _require_bool("Decision.completed", payload["completed"])
    error = _require_optional_str("Decision.error", payload["error"])
    result = payload["result"]
    if result is not None and not isinstance(result, dict):
        raise ValueError("Decision.result must be an object or null")
    if result is not None:
        check_wire_json_depth(result)
        check_wire_json_no_surrogates(result)
    prediction = _parse_prediction(payload["prediction"])
    raw_context = payload["context"]
    if not isinstance(raw_context, list):
        raise ValueError("Decision.context must be a list")
    context = tuple(_parse_context_item(item) for item in raw_context)
    return Decision(
        request=request,
        route=route,
        reason=reason,
        handler=handler,
        prediction=prediction,
        completed=completed,
        result=dict(result) if result is not None else None,
        context=context,
        error=error,
    )
