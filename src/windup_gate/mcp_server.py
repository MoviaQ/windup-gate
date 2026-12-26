"""Read-only offline MCP server over stdio (newline-delimited JSON-RPC 2.0)."""

import json
import math
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO, TextIO

from windup_gate.config import BuiltGate, GateConfig, build_gate
from windup_gate.formatting import format_context_block
from windup_gate.gate import Gate
from windup_gate.policy import Policy
from windup_gate.specialists.base import (
    LocalSpecialist,
    SpecialistInputError,
    SpecialistRuntimeError,
)
from windup_gate.specialists.localize_error import LocalizeErrorSpecialist
from windup_gate.specialists.repo_context import RepoContextSpecialist
from windup_gate.specialists.search_code import SearchCodeSpecialist
from windup_gate.specialists.select_tests import SelectTestsSpecialist
from windup_gate.specialists.workspace import is_within_workspace
from windup_gate.telemetry import TelemetryLogger, redact_text
from windup_gate.types import (
    ContextItem,
    Request,
    SpecialistOutcome,
    check_wire_json_depth,
    check_wire_json_no_surrogates,
    has_lone_surrogate,
    serialize_decision,
)

SERVER_NAME = "windup-gate"
SERVER_VERSION = "0.1.0"
SUPPORTED_PROTOCOL_VERSIONS = (
    "2025-11-25",
    "2025-06-18",
    "2025-03-26",
    "2024-11-05",
)
DEFAULT_PROTOCOL_VERSION = "2025-06-18"
MAX_MESSAGE_BYTES = 1024 * 1024
MAX_BATCH_SIZE = 32
MAX_CHANGED_FILES_ITEMS = 500

JSONRPC_PARSE_ERROR = -32700
JSONRPC_INVALID_REQUEST = -32600
JSONRPC_METHOD_NOT_FOUND = -32601
JSONRPC_INVALID_PARAMS = -32602
JSONRPC_INTERNAL_ERROR = -32603

READ_ONLY_ANNOTATIONS: dict[str, bool] = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}

_DISALLOWED_MCP_SPECIALISTS = frozenset({"ollama_helper"})

_GATE_PREFLIGHT_DESCRIPTION = (
    "Run local read-only pre-flight routing through Gate without calling an external LLM. "
    "completed is true only when route is 'local'."
)


def _reject_json_constant(token: str) -> Any:
    raise ValueError(f"Non-standard JSON constant not allowed: {token!r}")


def _parse_finite_float(raw: str) -> float:
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError(f"Non-finite float literal not allowed: {raw!r}")
    return value


def _loads_strict_json(raw: str) -> Any:
    return json.loads(
        raw,
        parse_constant=_reject_json_constant,
        parse_float=_parse_finite_float,
    )


def _dumps_compact_json(payload: Any) -> str:
    try:
        encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        encoded.encode("utf-8")
        return encoded
    except UnicodeEncodeError:
        return json.dumps(payload, ensure_ascii=True, allow_nan=False, separators=(",", ":"))


def _redact_secrets(text: str) -> str:
    return redact_text(text, redact_secrets=True, redact_paths=False)


def _redact_value(value: Any) -> Any:
    if isinstance(value, str):
        return _redact_secrets(value)
    if isinstance(value, dict):
        return {_redact_secrets(str(k)): _redact_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact_value(item) for item in value]
    return value


def _serialize_redacted_context(items: tuple[ContextItem, ...]) -> list[dict[str, Any]]:
    return [
        {
            "kind": item.kind,
            "source": _redact_secrets(item.source),
            "path": None if item.path is None else _redact_secrets(item.path),
            "start_line": item.start_line,
            "end_line": item.end_line,
            "content": _redact_secrets(item.content),
            "score": item.score,
        }
        for item in items
    ]


def _validate_workspace_root(workspace: Path | None) -> Path | None:
    if workspace is None:
        return None
    raw = str(workspace)
    if "\0" in raw or has_lone_surrogate(raw):
        raise ValueError("default_workspace must be a valid UTF-8 path without NUL bytes")
    if not workspace.is_dir():
        raise ValueError(f"Workspace directory does not exist: {workspace}")
    return workspace.resolve()


def _validate_str_value(
    name: str,
    value: Any,
    *,
    allow_empty: bool = False,
    forbid_nul: bool = False,
    max_chars: int | None = None,
) -> str:
    if not isinstance(value, str):
        raise ValueError(f"Argument '{name}' must be a string")
    if has_lone_surrogate(value):
        raise ValueError(f"Argument '{name}' contains a lone surrogate")
    if forbid_nul and "\0" in value:
        raise ValueError(f"Argument '{name}' must not contain NUL bytes")
    if not allow_empty and not value.strip():
        raise ValueError(f"Argument '{name}' must be a nonempty string")
    if max_chars is not None and len(value) > max_chars:
        raise ValueError("input_too_long")
    return value


def _require_str_arg(
    arguments: Mapping[str, Any],
    name: str,
    *,
    allow_empty: bool = False,
    forbid_nul: bool = False,
    max_chars: int | None = None,
) -> str:
    if name not in arguments or arguments[name] is None:
        raise ValueError(f"Missing required argument '{name}'")
    return _validate_str_value(
        name,
        arguments[name],
        allow_empty=allow_empty,
        forbid_nul=forbid_nul,
        max_chars=max_chars,
    )


def _optional_str_arg(
    arguments: Mapping[str, Any],
    name: str,
    *,
    allow_empty: bool = False,
    forbid_nul: bool = False,
    max_chars: int | None = None,
) -> str | None:
    if name not in arguments or arguments[name] is None:
        return None
    return _validate_str_value(
        name,
        arguments[name],
        allow_empty=allow_empty,
        forbid_nul=forbid_nul,
        max_chars=max_chars,
    )


def _require_bool_arg(arguments: Mapping[str, Any], name: str, *, default: bool = False) -> bool:
    if name not in arguments:
        return default
    value = arguments[name]
    if not isinstance(value, bool):
        raise ValueError(f"Argument '{name}' must be a boolean")
    return value


def _require_str_list_arg(
    arguments: Mapping[str, Any],
    name: str,
    *,
    max_items: int = MAX_CHANGED_FILES_ITEMS,
    max_total_chars: int | None = None,
) -> list[str] | None:
    if name not in arguments or arguments[name] is None:
        return None
    value = arguments[name]
    if not isinstance(value, list):
        raise ValueError(f"Argument '{name}' must be a list of strings")
    if len(value) > max_items:
        raise ValueError("input_too_long")
    result: list[str] = []
    total_chars = 0
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"Argument '{name}' entries must be nonempty strings")
        if has_lone_surrogate(item) or "\0" in item:
            raise ValueError(f"Argument '{name}' entries must be valid UTF-8 without NUL bytes")
        total_chars += len(item)
        if max_total_chars is not None and total_chars > max_total_chars:
            raise ValueError("input_too_long")
        result.append(item)
    return result


def _reject_unknown_args(arguments: Mapping[str, Any], allowed: frozenset[str]) -> None:
    unknown = sorted(set(arguments) - allowed)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")


def _tool_schema(
    properties: dict[str, Any],
    *,
    required: tuple[str, ...] = (),
) -> dict[str, Any]:
    schema: dict[str, Any] = {
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
    }
    if required:
        schema["required"] = list(required)
    return schema


def _workspace_property(has_default: bool) -> dict[str, Any]:
    desc = (
        "Path to target workspace directory (optional; defaults to configured server workspace "
        "and must stay within it)."
        if has_default
        else "Absolute path to target workspace directory."
    )
    return {"type": "string", "description": desc}


@dataclass(frozen=True)
class _ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[[Mapping[str, Any]], tuple[dict[str, Any], bool]]


@dataclass(frozen=True)
class _SpecialistBinding:
    description: str
    build_schema: Callable[[bool], dict[str, Any]]
    build_request: Callable[["MCPServer", Mapping[str, Any]], Request]


def _schema_repo_context(has_default: bool) -> dict[str, Any]:
    return _tool_schema(
        {"workspace": _workspace_property(has_default)},
        required=() if has_default else ("workspace",),
    )


def _request_repo_context(server: "MCPServer", arguments: Mapping[str, Any]) -> Request:
    _reject_unknown_args(arguments, frozenset({"workspace"}))
    raw_ws = _optional_str_arg(arguments, "workspace", forbid_nul=True)
    return Request(text="repo_context", workspace=server._resolve_workspace(raw_ws, required=True))


def _schema_search_code(has_default: bool) -> dict[str, Any]:
    req = ("query",) if has_default else ("query", "workspace")
    return _tool_schema(
        {
            "query": {"type": "string", "description": "Search query or identifier."},
            "workspace": _workspace_property(has_default),
        },
        required=req,
    )


def _request_search_code(server: "MCPServer", arguments: Mapping[str, Any]) -> Request:
    _reject_unknown_args(arguments, frozenset({"query", "workspace"}))
    query = _require_str_arg(arguments, "query", max_chars=server.policy.max_chars)
    raw_ws = _optional_str_arg(arguments, "workspace", forbid_nul=True)
    workspace = server._resolve_workspace(raw_ws, required=True)
    return Request(text=query, workspace=workspace, extra={"query": query})


def _schema_select_tests(has_default: bool) -> dict[str, Any]:
    return _tool_schema(
        {
            "workspace": _workspace_property(has_default),
            "changed_files": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Optional workspace-relative paths; defaults to git diff.",
            },
        },
        required=() if has_default else ("workspace",),
    )


def _request_select_tests(server: "MCPServer", arguments: Mapping[str, Any]) -> Request:
    _reject_unknown_args(arguments, frozenset({"workspace", "changed_files"}))
    raw_ws = _optional_str_arg(arguments, "workspace", forbid_nul=True)
    workspace = server._resolve_workspace(raw_ws, required=True)
    changed = _require_str_list_arg(
        arguments,
        "changed_files",
        max_items=MAX_CHANGED_FILES_ITEMS,
        max_total_chars=server.policy.max_chars,
    )
    extra: dict[str, Any] = {} if changed is None else {"changed_files": changed}
    return Request(text="select_tests", workspace=workspace, extra=extra)


def _schema_localize_error(has_default: bool) -> dict[str, Any]:
    req = ("traceback",) if has_default else ("traceback", "workspace")
    return _tool_schema(
        {
            "traceback": {
                "type": "string",
                "description": "Python traceback containing File/line frames.",
            },
            "workspace": _workspace_property(has_default),
        },
        required=req,
    )


def _request_localize_error(server: "MCPServer", arguments: Mapping[str, Any]) -> Request:
    _reject_unknown_args(arguments, frozenset({"traceback", "workspace"}))
    traceback_text = _require_str_arg(arguments, "traceback", max_chars=server.policy.max_chars)
    raw_ws = _optional_str_arg(arguments, "workspace", forbid_nul=True)
    workspace = server._resolve_workspace(raw_ws, required=True)
    return Request(text=traceback_text, workspace=workspace)


def _schema_detect_language(has_default: bool) -> dict[str, Any]:
    del has_default
    return _tool_schema(
        {
            "target_text": {
                "type": "string",
                "description": "Text whose language should be identified.",
            }
        },
        required=("target_text",),
    )


def _request_detect_language(server: "MCPServer", arguments: Mapping[str, Any]) -> Request:
    _reject_unknown_args(arguments, frozenset({"target_text"}))
    target = _require_str_arg(arguments, "target_text", max_chars=server.policy.max_chars)
    return Request(text="detect_language", target_text=target)


def _schema_tool_hints(has_default: bool) -> dict[str, Any]:
    del has_default
    return _tool_schema(
        {
            "text": {
                "type": "string",
                "description": "Task description to match against the tool catalog.",
            }
        },
        required=("text",),
    )


def _request_tool_hints(server: "MCPServer", arguments: Mapping[str, Any]) -> Request:
    _reject_unknown_args(arguments, frozenset({"text"}))
    text = _require_str_arg(arguments, "text", max_chars=server.policy.max_chars)
    return Request(text=text)


def _schema_generic_specialist(has_default: bool) -> dict[str, Any]:
    return _tool_schema(
        {
            "text": {"type": "string", "description": "Input text for specialist."},
            "workspace": _workspace_property(has_default),
        },
        required=("text",),
    )


def _request_generic_specialist(server: "MCPServer", arguments: Mapping[str, Any]) -> Request:
    _reject_unknown_args(arguments, frozenset({"text", "workspace"}))
    text = _require_str_arg(arguments, "text", max_chars=server.policy.max_chars)
    raw_ws = _optional_str_arg(arguments, "workspace", forbid_nul=True)
    workspace = server._resolve_workspace(raw_ws, required=False)
    return Request(text=text, workspace=workspace)


_SPECIALIST_BINDINGS: dict[str, _SpecialistBinding] = {
    "repo_context": _SpecialistBinding(
        description=(
            "Return a read-only file map and optional Git summary for a workspace, "
            "skipping sensitive files and secrets."
        ),
        build_schema=_schema_repo_context,
        build_request=_request_repo_context,
    ),
    "search_code": _SpecialistBinding(
        description=(
            "Search local file names and source text in a workspace and return short "
            "redacted snippets."
        ),
        build_schema=_schema_search_code,
        build_request=_request_search_code,
    ),
    "select_tests": _SpecialistBinding(
        description=(
            "Map changed files (from git diff or changed_files) to related test files "
            "without running tests."
        ),
        build_schema=_schema_select_tests,
        build_request=_request_select_tests,
    ),
    "localize_error": _SpecialistBinding(
        description=(
            "Parse a Python traceback and return redacted code snippets around local frames "
            "inside the workspace."
        ),
        build_schema=_schema_localize_error,
        build_request=_request_localize_error,
    ),
    "detect_language": _SpecialistBinding(
        description=(
            "Detect the language of target_text locally using configured windup-language-recog "
            "weights, preserving uncertainty ('und')."
        ),
        build_schema=_schema_detect_language,
        build_request=_request_detect_language,
    ),
    "tool_hints": _SpecialistBinding(
        description=(
            "Match a task description against the configured local tool catalog by keywords "
            "without executing any tool."
        ),
        build_schema=_schema_tool_hints,
        build_request=_request_tool_hints,
    ),
}

_DEFAULT_SPECIALIST_BINDING = _SpecialistBinding(
    description="Local read-only specialist.",
    build_schema=_schema_generic_specialist,
    build_request=_request_generic_specialist,
)


def _coding_specialists() -> tuple[LocalSpecialist, ...]:
    return (
        RepoContextSpecialist(),
        SearchCodeSpecialist(),
        SelectTestsSpecialist(),
        LocalizeErrorSpecialist(),
    )


class MCPServer:
    """Offline read-only MCP server exposing Gate and configured local specialists over stdio."""

    def __init__(
        self,
        built: BuiltGate,
        *,
        default_workspace: Path | None = None,
        include_coding_tools: bool = False,
        err_stream: TextIO | None = None,
    ) -> None:
        self.err_stream = sys.stderr if err_stream is None else err_stream
        allowed_specialists: dict[str, LocalSpecialist] = {}
        for label, specialist in built.gate.specialists.items():
            if specialist.name in _DISALLOWED_MCP_SPECIALISTS:
                self._log(
                    f"Skipping specialist '{specialist.name}' in offline MCP mode "
                    "(network/loopback helper is disabled for MCP)"
                )
                continue
            allowed_specialists[label] = specialist
        offline_gate = Gate(
            built.gate.router,
            built.gate.policy,
            specialists=allowed_specialists,
            telemetry=built.gate.telemetry,
        )
        self.built = BuiltGate(gate=offline_gate, router_error=built.router_error)
        self.policy: Policy = offline_gate.policy
        self.default_workspace = _validate_workspace_root(default_workspace)
        self._tools: dict[str, _ToolSpec] = {}
        self._register_tools(include_coding_tools=include_coding_tools)

    def _log(self, message: str) -> None:
        print(message, file=self.err_stream, flush=True)

    def _resolve_workspace(self, raw: str | None, *, required: bool) -> Path | None:
        if raw is None:
            if self.default_workspace is not None:
                return self.default_workspace
            if required:
                raise ValueError("workspace_required")
            return None
        candidate = Path(raw)
        if self.default_workspace is not None:
            resolved_candidate = (
                candidate if candidate.is_absolute() else self.default_workspace / candidate
            )
            if not is_within_workspace(resolved_candidate, self.default_workspace):
                raise ValueError("workspace escapes configured server workspace")
            target = resolved_candidate.resolve()
        else:
            if not candidate.is_absolute():
                raise ValueError("workspace must be an absolute path")
            target = candidate.resolve()
        if not target.is_dir():
            raise ValueError("workspace_not_found")
        return target

    def _register_tool(self, spec: _ToolSpec) -> None:
        self._tools[spec.name] = spec

    def _register_specialist_tool(self, specialist: LocalSpecialist, *, label: str | None) -> None:
        if specialist.name in _DISALLOWED_MCP_SPECIALISTS:
            self._log(
                f"Skipping specialist '{specialist.name}' in offline MCP mode "
                "(network/loopback helper is disabled for MCP)"
            )
            return
        base_name = specialist.name
        tool_name = (
            base_name
            if base_name not in self._tools
            else f"{base_name}_{label or len(self._tools)}"
        )
        binding = _SPECIALIST_BINDINGS.get(base_name, _DEFAULT_SPECIALIST_BINDING)
        description = (
            binding.description
            if base_name in _SPECIALIST_BINDINGS
            else f"Local read-only specialist '{base_name}' (mode={specialist.mode})."
        )

        def _invoke(arguments: Mapping[str, Any]) -> tuple[dict[str, Any], bool]:
            return self._call_specialist(specialist, binding, arguments)

        self._register_tool(
            _ToolSpec(
                name=tool_name,
                description=description,
                input_schema=binding.build_schema(self.default_workspace is not None),
                handler=_invoke,
            )
        )

    def _register_tools(self, *, include_coding_tools: bool) -> None:
        has_default = self.default_workspace is not None
        self._register_tool(
            _ToolSpec(
                name="gate_preflight",
                description=_GATE_PREFLIGHT_DESCRIPTION,
                input_schema=_tool_schema(
                    {
                        "text": {"type": "string", "description": "Original user prompt."},
                        "workspace": _workspace_property(has_default),
                        "target_text": {
                            "type": "string",
                            "description": "Optional target text (e.g. for language detection).",
                        },
                        "requires_history": {
                            "type": "boolean",
                            "description": "True when the prompt depends on prior turns.",
                        },
                        "include_context_block": {
                            "type": "boolean",
                            "description": "Include formatted context_block for enrich routes.",
                        },
                    },
                    required=("text",),
                ),
                handler=self._call_gate_preflight,
            )
        )

        registered_names: set[str] = set()
        for label, specialist in self.built.gate.specialists.items():
            self._register_specialist_tool(specialist, label=label)
            registered_names.add(specialist.name)

        if include_coding_tools:
            for specialist in _coding_specialists():
                if specialist.name not in registered_names:
                    self._register_specialist_tool(specialist, label=None)
                    registered_names.add(specialist.name)

    def _format_specialist_outcome(
        self, specialist: LocalSpecialist, outcome: SpecialistOutcome
    ) -> tuple[dict[str, Any], bool]:
        if outcome.specialist != specialist.name or outcome.mode != specialist.mode:
            return {"error": "specialist_unavailable"}, True
        if not outcome.accepted:
            return {
                "specialist": outcome.specialist,
                "mode": outcome.mode,
                "accepted": False,
                "completed": False,
                "reason": _redact_secrets(outcome.reason),
                "model_version": outcome.model_version,
                "latency_ms": outcome.latency_ms,
                "result": None,
                "context": [],
            }, False
        if outcome.mode == "solve":
            return {
                "specialist": outcome.specialist,
                "mode": "solve",
                "accepted": True,
                "completed": True,
                "reason": _redact_secrets(outcome.reason),
                "model_version": outcome.model_version,
                "latency_ms": outcome.latency_ms,
                "result": _redact_value(dict(outcome.payload)),
                "context": [],
            }, False
        budget_reason = self.policy.context_rejection_reason(outcome.context)
        if budget_reason:
            return {"error": budget_reason}, True
        return {
            "specialist": outcome.specialist,
            "mode": "enrich",
            "accepted": True,
            "completed": False,
            "reason": _redact_secrets(outcome.reason),
            "model_version": outcome.model_version,
            "latency_ms": outcome.latency_ms,
            "result": None,
            "context": _serialize_redacted_context(outcome.context),
        }, False

    def _call_specialist(
        self,
        specialist: LocalSpecialist,
        binding: _SpecialistBinding,
        arguments: Mapping[str, Any],
    ) -> tuple[dict[str, Any], bool]:
        try:
            request = binding.build_request(self, arguments)
            ineligible = specialist.can_handle(request)
            if ineligible:
                return {"error": _redact_secrets(ineligible)}, True
            outcome = specialist.run(request)
        except SpecialistInputError as exc:
            return {"error": _redact_secrets(str(exc))}, True
        except (SpecialistRuntimeError, ValueError, OSError, RuntimeError) as exc:
            self._log(
                f"MCP specialist '{specialist.name}' failed ({type(exc).__name__}): "
                f"{_redact_secrets(str(exc))}"
            )
            return {"error": _redact_secrets(str(exc))}, True
        return self._format_specialist_outcome(specialist, outcome)

    def _call_gate_preflight(self, arguments: Mapping[str, Any]) -> tuple[dict[str, Any], bool]:
        try:
            _reject_unknown_args(
                arguments,
                frozenset(
                    {
                        "text",
                        "workspace",
                        "target_text",
                        "requires_history",
                        "include_context_block",
                    }
                ),
            )
            text = _require_str_arg(arguments, "text", allow_empty=True)
            raw_ws = _optional_str_arg(arguments, "workspace", forbid_nul=True)
            workspace = self._resolve_workspace(raw_ws, required=False)
            target_text = _optional_str_arg(arguments, "target_text", allow_empty=True)
            requires_history = _require_bool_arg(arguments, "requires_history", default=False)
            include_block = _require_bool_arg(arguments, "include_context_block", default=False)
        except ValueError as exc:
            return {"error": _redact_secrets(str(exc))}, True

        request = Request(
            text=text,
            target_text=target_text,
            requires_history=requires_history,
            workspace=workspace,
        )
        try:
            decision = self.built.gate.analyze(request)
            payload = serialize_decision(decision)
            payload["reason"] = _redact_secrets(decision.reason)
            if decision.context:
                payload["context"] = _serialize_redacted_context(decision.context)
            if decision.result is not None:
                payload["result"] = _redact_value(payload["result"])
            if decision.error is not None:
                payload["error"] = _redact_secrets(decision.error)
            if include_block:
                block = format_context_block(decision, redact_secrets=True)
                payload["context_block"] = block or None
        except (OSError, RuntimeError, ValueError, TypeError) as exc:
            self._log(
                f"MCP gate_preflight failed ({type(exc).__name__}): {_redact_secrets(str(exc))}"
            )
            return {"error": _redact_secrets(str(exc))}, True
        return payload, False

    def _list_tools_result(self) -> dict[str, Any]:
        return {
            "tools": [
                {
                    "name": spec.name,
                    "description": spec.description,
                    "inputSchema": spec.input_schema,
                    "annotations": dict(READ_ONLY_ANNOTATIONS),
                }
                for spec in self._tools.values()
            ]
        }

    def _handle_initialize(self, params: Mapping[str, Any]) -> dict[str, Any]:
        requested = params.get("protocolVersion")
        negotiated = (
            requested
            if isinstance(requested, str) and requested in SUPPORTED_PROTOCOL_VERSIONS
            else DEFAULT_PROTOCOL_VERSION
        )
        return {
            "protocolVersion": negotiated,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        }

    def _handle_tools_call(
        self, request_id: str | int | None, params: Mapping[str, Any]
    ) -> dict[str, Any]:
        name = params.get("name")
        if not isinstance(name, str) or not name:
            return _error_response(
                request_id, JSONRPC_INVALID_PARAMS, "tools/call requires string 'name'"
            )
        spec = self._tools.get(name)
        if spec is None:
            return _error_response(request_id, JSONRPC_INVALID_PARAMS, f"Unknown tool: {name!r}")
        raw_arguments = params.get("arguments")
        if raw_arguments is None:
            arguments: Mapping[str, Any] = {}
        elif isinstance(raw_arguments, Mapping):
            arguments = raw_arguments
        else:
            return _error_response(
                request_id, JSONRPC_INVALID_PARAMS, "tools/call 'arguments' must be an object"
            )
        payload, is_error = spec.handler(arguments)
        return _result_response(
            request_id,
            {
                "content": [{"type": "text", "text": _dumps_compact_json(payload)}],
                "isError": is_error,
            },
        )

    def handle_message(self, message: Any) -> dict[str, Any] | None:
        if not isinstance(message, Mapping):
            return _error_response(None, JSONRPC_INVALID_REQUEST, "Request must be a JSON object")
        is_notification = "id" not in message
        raw_id = message.get("id")
        if not is_notification and (
            isinstance(raw_id, bool) or (raw_id is not None and not isinstance(raw_id, (str, int)))
        ):
            return _error_response(None, JSONRPC_INVALID_REQUEST, "Invalid JSON-RPC 'id'")
        request_id: str | int | None = None if is_notification else raw_id
        if message.get("jsonrpc") != "2.0":
            return _error_response(
                request_id, JSONRPC_INVALID_REQUEST, "jsonrpc field must be '2.0'"
            )
        method = message.get("method")
        if not isinstance(method, str) or not method:
            return _error_response(
                request_id, JSONRPC_INVALID_REQUEST, "method must be a nonempty string"
            )
        if is_notification:
            return None
        raw_params = message.get("params")
        if raw_params is None:
            params: Mapping[str, Any] = {}
        elif isinstance(raw_params, Mapping):
            params = raw_params
        else:
            return _error_response(request_id, JSONRPC_INVALID_PARAMS, "params must be an object")

        if method == "initialize":
            return _result_response(request_id, self._handle_initialize(params))
        if method == "ping":
            return _result_response(request_id, {})
        if method == "tools/list":
            return _result_response(request_id, self._list_tools_result())
        if method == "tools/call":
            return self._handle_tools_call(request_id, params)
        return _error_response(request_id, JSONRPC_METHOD_NOT_FOUND, f"Method not found: {method}")

    def handle_payload(self, payload: Any) -> dict[str, Any] | list[dict[str, Any]] | None:
        if isinstance(payload, list):
            if not payload:
                return _error_response(
                    None, JSONRPC_INVALID_REQUEST, "Batch request must not be empty"
                )
            if len(payload) > MAX_BATCH_SIZE:
                return _error_response(
                    None,
                    JSONRPC_INVALID_REQUEST,
                    f"Batch request exceeds maximum size of {MAX_BATCH_SIZE}",
                )
            responses = [
                reply for item in payload if (reply := self.handle_message(item)) is not None
            ]
            return responses or None
        return self.handle_message(payload)

    def handle_line(self, line: str) -> str | None:
        if not line.strip():
            return None
        if len(line.encode("utf-8", errors="replace")) > MAX_MESSAGE_BYTES:
            return _dumps_compact_json(
                _error_response(None, JSONRPC_PARSE_ERROR, "Message exceeds maximum size")
            )
        try:
            payload = _loads_strict_json(line)
            check_wire_json_depth(payload)
            check_wire_json_no_surrogates(payload)
        except (ValueError, RecursionError, UnicodeError) as exc:
            return _dumps_compact_json(
                _error_response(None, JSONRPC_PARSE_ERROR, f"Parse error: {exc}")
            )
        try:
            response = self.handle_payload(payload)
            if response is None:
                return None
            return _dumps_compact_json(response)
        except (ValueError, TypeError, OverflowError, RecursionError, RuntimeError, OSError) as exc:
            self._log(f"MCP internal error ({type(exc).__name__}): {_redact_secrets(str(exc))}")
            return _dumps_compact_json(
                _error_response(None, JSONRPC_INTERNAL_ERROR, f"Internal error: {exc}")
            )

    def _drain_oversized_line(self, reader: BinaryIO | TextIO) -> None:
        while True:
            try:
                tail = reader.readline(MAX_MESSAGE_BYTES)
            except UnicodeDecodeError:
                continue
            if (
                not tail
                or (isinstance(tail, bytes) and tail.endswith(b"\n"))
                or (isinstance(tail, str) and tail.endswith("\n"))
            ):
                break

    def _serve_stream(self, reader: BinaryIO | TextIO, writer: TextIO) -> None:
        while True:
            try:
                chunk = reader.readline(MAX_MESSAGE_BYTES + 1)
            except UnicodeDecodeError as exc:
                reply: str | None = _dumps_compact_json(
                    _error_response(None, JSONRPC_PARSE_ERROR, f"Parse error: {exc}")
                )
                writer.write(reply + "\n")
                writer.flush()
                continue
            if not chunk:
                break
            if isinstance(chunk, bytes):
                if len(chunk) > MAX_MESSAGE_BYTES and not chunk.endswith(b"\n"):
                    self._drain_oversized_line(reader)
                    reply = _dumps_compact_json(
                        _error_response(None, JSONRPC_PARSE_ERROR, "Message exceeds maximum size")
                    )
                else:
                    try:
                        line = chunk.decode("utf-8", errors="strict")
                    except UnicodeDecodeError as exc:
                        reply = _dumps_compact_json(
                            _error_response(None, JSONRPC_PARSE_ERROR, f"Parse error: {exc}")
                        )
                    else:
                        reply = self.handle_line(line)
            else:
                if len(chunk) > MAX_MESSAGE_BYTES and not chunk.endswith("\n"):
                    self._drain_oversized_line(reader)
                    reply = _dumps_compact_json(
                        _error_response(None, JSONRPC_PARSE_ERROR, "Message exceeds maximum size")
                    )
                else:
                    reply = self.handle_line(chunk)
            if reply is not None:
                writer.write(reply + "\n")
                writer.flush()

    def serve_stdio(
        self,
        in_stream: BinaryIO | TextIO | None = None,
        out_stream: TextIO | None = None,
    ) -> None:
        reader: BinaryIO | TextIO = sys.stdin.buffer if in_stream is None else in_stream
        writer = sys.stdout if out_stream is None else out_stream
        try:
            self._serve_stream(reader, writer)
        except (KeyboardInterrupt, BrokenPipeError):
            return


def _result_response(request_id: str | int | None, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error_response(request_id: str | int | None, code: int, message: str) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": code, "message": _redact_secrets(message)},
    }


def build_mcp_server(
    config: GateConfig | None = None,
    *,
    default_workspace: Path | None = None,
    include_coding_tools: bool | None = None,
    telemetry: TelemetryLogger | None = None,
    err_stream: TextIO | None = None,
) -> MCPServer:
    err = sys.stderr if err_stream is None else err_stream
    effective_config = GateConfig() if config is None else config
    effective_coding = (config is None) if include_coding_tools is None else include_coding_tools
    built = build_gate(effective_config)
    built.gate.telemetry = telemetry
    if built.router_error is not None:
        print(f"Model unavailable: {built.router_error}", file=err, flush=True)
    return MCPServer(
        built,
        default_workspace=default_workspace,
        include_coding_tools=effective_coding,
        err_stream=err,
    )
