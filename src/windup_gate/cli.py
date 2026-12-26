"""CLI output is pure JSON on stdout; operational errors go to stderr."""

import argparse
import json
import re
import sys
import threading
from dataclasses import replace
from pathlib import Path
from typing import Any

from windup_gate.config import (
    DEFAULT_ROUTER_MODEL,
    ConfigError,
    GateConfig,
    LanguageSettings,
    SpecialistConfig,
    build_gate,
    load_config,
)
from windup_gate.data import DatasetError
from windup_gate.server import (
    DEFAULT_CLIENT_TIMEOUT,
    DEFAULT_HOST,
    DEFAULT_PORT,
    DEFAULT_REQUEST_TIMEOUT,
    create_server,
    preflight_via_daemon,
    read_auth_token,
    serve_until_signal,
)
from windup_gate.specialists.language import WindupLanguageSpecialist
from windup_gate.telemetry import (
    DEFAULT_EXPORT_PATH,
    DEFAULT_LOG_PATH,
    DEFAULT_SOURCE,
    TelemetryLogger,
    export_samples,
    redact_text,
)
from windup_gate.types import Decision, Request, has_lone_surrogate, serialize_decision

_BACKTICK_RUN = re.compile(r"`+")
_POLICY_FLAG_SPECS: tuple[tuple[str, str, type[float] | type[int]], ...] = (
    ("--min-score", "min_score", float),
    ("--min-margin", "min_margin", float),
    ("--enrich-min-score", "enrich_min_score", float),
    ("--enrich-min-margin", "enrich_min_margin", float),
    ("--max-chars", "max_chars", int),
    ("--max-context-chars", "max_context_chars", int),
    ("--max-context-items", "max_context_items", int),
)


def _sanitize_header_field(value: str) -> str:
    return " ".join(value.replace("\r", " ").replace("\n", " ").split())


def format_context_block(decision: Decision, *, redact_secrets: bool = True) -> str:
    """Format an enrich decision's context items inside a collision-proof fence."""
    if decision.route != "enrich" or not decision.context:
        return ""
    body_lines: list[str] = []
    for item in decision.context:
        source = _sanitize_header_field(item.source)
        if redact_secrets:
            source = redact_text(source, redact_secrets=True, redact_paths=False)
        header = f"- ({item.kind}, source={source}"
        if item.path:
            location = _sanitize_header_field(item.path)
            if redact_secrets:
                location = redact_text(location, redact_secrets=True, redact_paths=False)
            if item.start_line is not None:
                end = item.end_line if item.end_line is not None else item.start_line
                location = f"{location}:{item.start_line}-{end}"
            header += f", path={location}"
        if item.score is not None:
            header += f", score={item.score:.3f}"
        header += ")"
        body_lines.append(header)
        if item.content:
            content = (
                redact_text(item.content, redact_secrets=True, redact_paths=False)
                if redact_secrets
                else item.content
            )
            body_lines.append(content)
    body = "\n".join(body_lines)
    longest_run = max((len(match.group(0)) for match in _BACKTICK_RUN.finditer(body)), default=0)
    fence = "`" * max(3, longest_run + 1)
    return f"{fence}windup-gate-context\n{body}\n{fence}"


def _extract_policy_overrides(args: argparse.Namespace) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    for _, attr, _ in _POLICY_FLAG_SPECS:
        value = getattr(args, attr, None)
        if value is not None:
            overrides[attr] = value
    return overrides


def _apply_language_override(
    specialists: tuple[SpecialistConfig, ...], language_model: Path | None
) -> tuple[SpecialistConfig, ...]:
    if language_model is None:
        return specialists
    updated: list[SpecialistConfig] = []
    matched = False
    for spec in specialists:
        if spec.kind == "windup_language":
            matched = True
            updated.append(
                replace(spec, enabled=True, settings=LanguageSettings(model=language_model))
            )
        else:
            updated.append(spec)
    if not matched:
        updated.append(
            SpecialistConfig(
                label=WindupLanguageSpecialist.name,
                kind="windup_language",
                enabled=True,
                settings=LanguageSettings(model=language_model),
            )
        )
    return tuple(updated)


def _report_decision_error(decision: Decision) -> None:
    if not decision.error:
        return
    if decision.handler is None:
        print(f"Daemon unavailable: {decision.error}", file=sys.stderr)
    else:
        print(f"Specialist '{decision.handler}' unavailable: {decision.error}", file=sys.stderr)


def _build_telemetry(args: argparse.Namespace) -> TelemetryLogger | None:
    if args.telemetry_log is None:
        return None
    return TelemetryLogger(
        args.telemetry_log,
        store_text=not args.telemetry_no_text,
        redact_secrets=True,
        redact_paths=not args.telemetry_keep_paths,
    )


def _read_token_flag(args: argparse.Namespace) -> str | None:
    return None if args.auth_token_env is None else read_auth_token(args.auth_token_env)


def _preflight_local(args: argparse.Namespace, request: Request) -> Decision:
    base = load_config(args.config) if args.config else GateConfig()
    if args.model is not None and base.router_kind == "rules":
        raise ConfigError("--model cannot be used with [router].kind='rules'")
    specialists = _apply_language_override(base.specialists, args.language_model)
    config = replace(
        base,
        router_model=args.model if args.model is not None else base.router_model,
        specialists=specialists,
    )
    built = build_gate(config, policy_overrides=_extract_policy_overrides(args))
    built.gate.telemetry = _build_telemetry(args)
    if built.router_error is not None:
        print(f"Model unavailable: {built.router_error}", file=sys.stderr)
    decision = built.gate.analyze(request)
    _report_decision_error(decision)
    return decision


def _preflight_daemon(
    args: argparse.Namespace, request: Request, root_parser: argparse.ArgumentParser
) -> Decision:
    if (
        args.config is not None
        or args.model is not None
        or args.language_model is not None
        or args.telemetry_log is not None
        or args.telemetry_no_text
        or args.telemetry_keep_paths
        or _extract_policy_overrides(args)
    ):
        root_parser.error(
            "Local config/model/policy/telemetry flags cannot be combined with --socket or --url"
        )
    decision = preflight_via_daemon(
        request,
        url=args.url,
        socket_path=args.socket,
        timeout=args.timeout,
        auth_token=_read_token_flag(args),
    )
    _report_decision_error(decision)
    return decision


def _cmd_train(args: argparse.Namespace, root_parser: argparse.ArgumentParser) -> dict[str, Any]:
    from windup_gate.training import train, train_calibrated

    if args.calibrated:
        folds = 5 if args.folds is None else args.folds
        return train_calibrated(args.data, args.output, seed=args.seed, folds=folds)
    if args.folds is not None:
        root_parser.error("--folds requires --calibrated")
    return train(args.data, args.output, seed=args.seed)


def _dumps_json_safe(payload: Any, *, indent: int | None = None) -> str:
    """Serialize to JSON, falling back to ASCII escaping if result is not UTF-8 encodable."""
    text = json.dumps(payload, ensure_ascii=False, indent=indent, allow_nan=False)
    try:
        text.encode("utf-8")
        return text
    except UnicodeEncodeError:
        return json.dumps(payload, ensure_ascii=True, indent=indent, allow_nan=False)


def _write_json_output(payload: dict[str, Any], output_path: Path | None) -> None:
    if output_path is None:
        return
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(_dumps_json_safe(payload, indent=2) + "\n", encoding="utf-8")


def _cmd_evaluate(args: argparse.Namespace) -> dict[str, Any]:
    from windup_gate.evaluation import evaluate

    output = evaluate(
        args.data,
        args.model,
        split=args.split,
        min_score=args.min_score,
        min_margin=args.min_margin,
    )
    _write_json_output(output, args.output)
    return output


def _cmd_compare_calibration(args: argparse.Namespace) -> dict[str, Any]:
    from windup_gate.evaluation import compare_calibration

    output = compare_calibration(
        args.data,
        args.uncalibrated_model,
        args.calibrated_model,
        split=args.split,
    )
    _write_json_output(output, args.output)
    return output


def _cmd_doctor(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    from windup_gate.doctor import run_doctor

    report = run_doctor(args.config, args.socket)
    return report, 0 if report["ok"] else 1


def _cmd_preflight(
    args: argparse.Namespace, root_parser: argparse.ArgumentParser
) -> dict[str, Any]:
    if args.workspace is not None and not args.workspace.is_dir():
        raise ValueError(f"Workspace directory does not exist: {args.workspace}")
    if args.auth_token_env is not None and args.url is None:
        root_parser.error("--auth-token-env requires --url")
    for field_name, value in (("text", args.text), ("target_text", args.target_text)):
        if value is not None and has_lone_surrogate(value):
            raise ValueError(
                f"--{field_name.replace('_', '-')} contains a lone surrogate (invalid UTF-16); "
                "pass valid UTF-8 text"
            )
    if args.workspace is not None and has_lone_surrogate(str(args.workspace)):
        raise ValueError(
            "--workspace contains a lone surrogate (invalid UTF-16); pass a valid UTF-8 path"
        )
    request = Request(
        text=args.text,
        target_text=args.target_text,
        requires_history=args.requires_history,
        workspace=args.workspace,
    )
    if args.socket is not None or args.url is not None:
        decision = _preflight_daemon(args, request, root_parser)
    else:
        decision = _preflight_local(args, request)
    output = serialize_decision(decision)
    if args.include_context_block:
        block = format_context_block(decision)
        output["context_block"] = block or None
    return output


def _cmd_serve(args: argparse.Namespace, root_parser: argparse.ArgumentParser) -> None:
    if args.socket is not None and (args.host is not None or args.port is not None):
        root_parser.error("Use either --socket or --host/--port, not both")
    if args.socket is not None and args.auth_token_env is not None:
        root_parser.error("--auth-token-env applies to TCP only, not --socket")
    auth_token = _read_token_flag(args)
    config = load_config(args.config) if args.config else GateConfig()
    built = build_gate(config)
    built.gate.telemetry = _build_telemetry(args)
    if built.router_error is not None:
        print(f"Model unavailable: {built.router_error}", file=sys.stderr)
    host = DEFAULT_HOST if args.host is None else args.host
    port = DEFAULT_PORT if args.port is None else args.port
    server = create_server(
        built,
        host=host,
        port=port,
        socket_path=args.socket,
        request_timeout=args.request_timeout,
        auth_token=auth_token,
    )

    def on_ready() -> None:
        print(f"windup-gate daemon listening on {server.endpoint}", file=sys.stderr, flush=True)
        if args.warmup:
            threading.Thread(target=server.service.warmup, daemon=True).start()

    serve_until_signal(server, on_ready=on_ready)


def _cmd_export_logs(args: argparse.Namespace) -> dict[str, Any]:
    return export_samples(
        args.input,
        args.output,
        source=args.source,
        default_label=args.default_label,
        limit=args.limit,
        force=args.force,
    )


def _cmd_mcp(args: argparse.Namespace) -> None:
    from windup_gate.mcp_server import build_mcp_server

    if args.workspace is not None and has_lone_surrogate(str(args.workspace)):
        raise ValueError(
            "--workspace contains a lone surrogate (invalid UTF-16); pass a valid UTF-8 path"
        )
    config = load_config(args.config) if args.config else None
    server = build_mcp_server(
        config=config,
        default_workspace=args.workspace,
        include_coding_tools=args.coding_tools,
        telemetry=_build_telemetry(args),
    )
    server.serve_stdio()


def _add_policy_flags(command: argparse.ArgumentParser) -> None:
    for flag, _, value_type in _POLICY_FLAG_SPECS:
        command.add_argument(flag, type=value_type, default=None)


def _add_telemetry_flags(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--telemetry-log",
        type=Path,
        default=None,
        help="Opt-in local JSONL telemetry path (disabled by default)",
    )
    command.add_argument(
        "--telemetry-no-text",
        action="store_true",
        help="Omit prompt text from telemetry entries (keeps length and decision)",
    )
    command.add_argument(
        "--telemetry-keep-paths",
        action="store_true",
        help="Do not redact user-specific file paths in telemetry entries",
    )


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="windup-gate")
    commands = root.add_subparsers(dest="command", required=True)

    fit = commands.add_parser("train", help="Train on the train JSONL split only")
    fit.add_argument("--data", type=Path, default=Path("data/demo"))
    fit.add_argument("--output", type=Path, default=DEFAULT_ROUTER_MODEL)
    fit.add_argument("--seed", type=int, default=42)
    fit.add_argument(
        "--calibrated",
        action="store_true",
        help="Fit sigmoid calibration on grouped train folds (schema 2)",
    )
    fit.add_argument(
        "--folds",
        type=int,
        default=None,
        help="Number of GroupKFold splits for --calibrated (default: 5)",
    )

    analyze = commands.add_parser(
        "analyze", help="Return a routing decision without calling an LLM"
    )
    analyze.add_argument("text")
    analyze.add_argument("--target-text", default=None)
    analyze.add_argument("--requires-history", action="store_true")
    analyze.add_argument("--model", type=Path, default=DEFAULT_ROUTER_MODEL)
    analyze.add_argument(
        "--language-model",
        type=Path,
        default=None,
        help="Trusted local Wind-Up language weights; upstream source must be on PYTHONPATH",
    )
    _add_policy_flags(analyze)
    _add_telemetry_flags(analyze)
    analyze.set_defaults(
        config=None,
        workspace=None,
        socket=None,
        url=None,
        timeout=DEFAULT_CLIENT_TIMEOUT,
        include_context_block=False,
        auth_token_env=None,
    )

    preflight = commands.add_parser(
        "preflight",
        help="Run local pre-flight routing before an LLM using gate.toml or CLI flags",
    )
    preflight.add_argument("text")
    preflight.add_argument("--workspace", type=Path, default=None)
    preflight.add_argument("--target-text", default=None)
    preflight.add_argument("--requires-history", action="store_true")
    preflight.add_argument("--config", type=Path, default=None, help="Path to gate.toml")
    preflight.add_argument("--model", type=Path, default=None, help="Override router model path")
    preflight.add_argument(
        "--language-model", type=Path, default=None, help="Override local language weights path"
    )
    _add_policy_flags(preflight)
    _add_telemetry_flags(preflight)
    daemon_group = preflight.add_mutually_exclusive_group()
    daemon_group.add_argument(
        "--socket",
        type=Path,
        default=None,
        help="Send preflight request to a running local daemon Unix socket",
    )
    daemon_group.add_argument(
        "--url",
        default=None,
        help="Send preflight request to a running local daemon URL (http://127.0.0.1:PORT)",
    )
    preflight.add_argument(
        "--auth-token-env",
        default=None,
        metavar="VAR",
        help="Name of the environment variable holding the daemon Bearer token (--url only)",
    )
    preflight.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_CLIENT_TIMEOUT,
        help=f"Daemon request timeout in seconds (default: {DEFAULT_CLIENT_TIMEOUT})",
    )
    preflight.add_argument(
        "--include-context-block",
        action="store_true",
        help="Include collision-proof 'context_block' field in JSON output for enrich routes",
    )

    serve = commands.add_parser(
        "serve",
        help="Run a local loopback/Unix-socket daemon keeping router and specialists warm",
    )
    serve.add_argument("--config", type=Path, default=None, help="Path to gate.toml")
    serve.add_argument(
        "--host",
        default=None,
        help=f"Loopback host only (default: {DEFAULT_HOST})",
    )
    serve.add_argument(
        "--port",
        type=int,
        default=None,
        help=f"Local TCP port (default: {DEFAULT_PORT})",
    )
    serve.add_argument(
        "--socket",
        type=Path,
        default=None,
        help="Unix domain socket path (alternative to --host/--port)",
    )
    serve.add_argument(
        "--request-timeout",
        type=float,
        default=DEFAULT_REQUEST_TIMEOUT,
        help=f"Per-request socket timeout in seconds (default: {DEFAULT_REQUEST_TIMEOUT})",
    )
    serve.add_argument(
        "--auth-token-env",
        default=None,
        metavar="VAR",
        help="Require a Bearer token read from this environment variable (TCP only)",
    )
    serve.add_argument(
        "--warmup",
        action="store_true",
        help="Load configured specialists in the background once the daemon is listening",
    )
    _add_telemetry_flags(serve)

    export = commands.add_parser(
        "export-logs",
        help="Export deduplicated telemetry samples to JSONL for manual labeling",
    )
    export.add_argument("--input", type=Path, default=DEFAULT_LOG_PATH)
    export.add_argument("--output", type=Path, default=DEFAULT_EXPORT_PATH)
    export.add_argument("--source", default=DEFAULT_SOURCE)
    export.add_argument("--default-label", default="")
    export.add_argument("--limit", type=int, default=None)
    export.add_argument(
        "--force", action="store_true", help="Allow overwriting an existing output file"
    )

    report = commands.add_parser("evaluate", help="Evaluate held-out intent classification")
    report.add_argument("--data", type=Path, default=Path("data/demo"))
    report.add_argument("--split", choices=("validation", "test"), default="validation")
    report.add_argument("--output", type=Path)
    report.add_argument(
        "--model",
        type=Path,
        default=DEFAULT_ROUTER_MODEL,
        help="Trusted local joblib artifact only",
    )
    report.add_argument("--min-score", type=float, default=0.6)
    report.add_argument("--min-margin", type=float, default=0.15)

    calibration = commands.add_parser(
        "compare-calibration",
        help="Compare uncalibrated and calibrated models on the validation split",
    )
    calibration.add_argument("--data", type=Path, default=Path("data/demo"))
    calibration.add_argument("--uncalibrated-model", type=Path, required=True)
    calibration.add_argument("--calibrated-model", type=Path, required=True)
    calibration.add_argument(
        "--split",
        choices=("validation", "test"),
        default="validation",
        help="Calibration comparison is validation-only; test is rejected",
    )
    calibration.add_argument("--output", type=Path, default=None)

    doctor = commands.add_parser(
        "doctor",
        help="Run read-only offline diagnostics for config, models, packages and permissions",
    )
    doctor.add_argument("--config", type=Path, default=None, help="Path to gate.toml")
    doctor.add_argument(
        "--socket", type=Path, default=None, help="Unix domain socket path to validate"
    )

    mcp = commands.add_parser(
        "mcp",
        help="Run a read-only offline MCP server over stdio (JSON-RPC on stdin/stdout)",
    )
    mcp.add_argument("--config", type=Path, default=None, help="Path to gate.toml")
    mcp.add_argument(
        "--workspace",
        type=Path,
        default=None,
        help="Default and confined workspace directory for coding tools",
    )
    mcp.add_argument(
        "--coding-tools",
        action="store_true",
        default=None,
        help="Also expose built-in read-only coding specialists when using --config",
    )
    _add_telemetry_flags(mcp)
    return root


def main(argv: list[str] | None = None) -> int:
    root_parser = parser()
    args = root_parser.parse_args(argv)
    try:
        exit_code = 0
        if args.command == "serve":
            _cmd_serve(args, root_parser)
            return 0
        if args.command == "mcp":
            _cmd_mcp(args)
            return 0
        if args.command == "doctor":
            output, exit_code = _cmd_doctor(args)
        elif args.command == "train":
            output = _cmd_train(args, root_parser)
        elif args.command == "evaluate":
            output = _cmd_evaluate(args)
        elif args.command == "compare-calibration":
            output = _cmd_compare_calibration(args)
        elif args.command == "export-logs":
            output = _cmd_export_logs(args)
        else:
            output = _cmd_preflight(args, root_parser)
    except (ConfigError, DatasetError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(_dumps_json_safe(output, indent=2))
    return exit_code
