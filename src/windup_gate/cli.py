"""CLI output is pure JSON on stdout; operational errors go to stderr."""

import argparse
import json
import re
import signal
import sys
import threading
from pathlib import Path
from typing import Any

from windup_gate.config import (
    DEFAULT_ROUTER_MODEL,
    ConfigError,
    GateConfig,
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
)
from windup_gate.specialists.language import WindupLanguageSpecialist
from windup_gate.types import Decision, Request, serialize_decision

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


def format_context_block(decision: Decision) -> str:
    """Format an enrich decision's context items inside a collision-proof fence."""
    if decision.route != "enrich" or not decision.context:
        return ""
    body_lines: list[str] = []
    for item in decision.context:
        source = _sanitize_header_field(item.source)
        header = f"- ({item.kind}, source={source}"
        if item.path:
            location = _sanitize_header_field(item.path)
            if item.start_line is not None:
                end = item.end_line if item.end_line is not None else item.start_line
                location = f"{location}:{item.start_line}-{end}"
            header += f", path={location}"
        if item.score is not None:
            header += f", score={item.score:.3f}"
        header += ")"
        body_lines.append(header)
        if item.content:
            body_lines.append(item.content)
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
                SpecialistConfig(
                    label=spec.label,
                    kind=spec.kind,
                    enabled=spec.enabled,
                    model=language_model,
                )
            )
        else:
            updated.append(spec)
    if not matched:
        updated.append(
            SpecialistConfig(
                label=WindupLanguageSpecialist.name,
                kind="windup_language",
                enabled=True,
                model=language_model,
            )
        )
    return tuple(updated)


def _run_gate(
    config: GateConfig,
    request: Request,
    *,
    policy_overrides: dict[str, Any] | None = None,
) -> Decision:
    built = build_gate(config, policy_overrides=policy_overrides)
    if built.router_error is not None:
        print(f"Model unavailable: {built.router_error}", file=sys.stderr)
    decision = built.gate.analyze(request)
    if decision.error:
        print(f"Specialist '{decision.handler}' unavailable: {decision.error}", file=sys.stderr)
    return decision


def _cmd_train(args: argparse.Namespace, root_parser: argparse.ArgumentParser) -> dict[str, Any]:
    from windup_gate.training import train, train_calibrated

    if args.calibrated:
        folds = 5 if args.folds is None else args.folds
        return train_calibrated(args.data, args.output, seed=args.seed, folds=folds)
    if args.folds is not None:
        root_parser.error("--folds requires --calibrated")
    return train(args.data, args.output, seed=args.seed)


def _cmd_evaluate(args: argparse.Namespace) -> dict[str, Any]:
    from windup_gate.evaluation import evaluate

    output = evaluate(
        args.data,
        args.model,
        split=args.split,
        min_score=args.min_score,
        min_margin=args.min_margin,
    )
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return output


def _cmd_preflight(
    args: argparse.Namespace, root_parser: argparse.ArgumentParser
) -> dict[str, Any]:
    if args.workspace is not None and not args.workspace.is_dir():
        raise ValueError(f"Workspace directory does not exist: {args.workspace}")
    daemon_socket = getattr(args, "socket", None)
    daemon_url = getattr(args, "url", None)
    if daemon_socket is not None and daemon_url is not None:
        root_parser.error("Use either --socket or --url, not both")

    request = Request(
        text=args.text,
        target_text=args.target_text,
        requires_history=args.requires_history,
        workspace=args.workspace,
    )
    if daemon_socket is not None or daemon_url is not None:
        if (
            args.config is not None
            or args.model is not None
            or args.language_model is not None
            or _extract_policy_overrides(args)
        ):
            root_parser.error(
                "Local config/model/policy flags cannot be combined with --socket or --url"
            )
        decision = preflight_via_daemon(
            request,
            url=daemon_url,
            socket_path=daemon_socket,
            timeout=args.timeout,
        )
        if decision.error:
            print(f"Specialist '{decision.handler}' unavailable: {decision.error}", file=sys.stderr)
    else:
        base = load_config(args.config) if args.config else GateConfig()
        router_model = args.model if args.model is not None else base.router_model
        specialists = _apply_language_override(base.specialists, args.language_model)
        config = GateConfig(
            router_model=router_model,
            policy_overrides=base.policy_overrides,
            specialists=specialists,
        )
        decision = _run_gate(config, request, policy_overrides=_extract_policy_overrides(args))
    output = serialize_decision(decision)
    if getattr(args, "include_context_block", False):
        block = format_context_block(decision)
        output["context_block"] = block or None
    return output


def _cmd_serve(args: argparse.Namespace, root_parser: argparse.ArgumentParser) -> int:
    if args.socket is not None and (args.host is not None or args.port is not None):
        root_parser.error("Use either --socket or --host/--port, not both")
    config = load_config(args.config) if args.config else GateConfig()
    built = build_gate(config)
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
    )
    is_main_thread = threading.current_thread() is threading.main_thread()
    previous_sigterm = signal.getsignal(signal.SIGTERM) if is_main_thread else None

    def _stop_handler(_signum: int, _frame: Any) -> None:
        raise KeyboardInterrupt

    if is_main_thread:
        signal.signal(signal.SIGTERM, _stop_handler)
    print(f"windup-gate daemon listening on {server.endpoint}", file=sys.stderr, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if is_main_thread and previous_sigterm is not None:
            signal.signal(signal.SIGTERM, previous_sigterm)
        server.server_close()
    return 0


def _add_policy_flags(command: argparse.ArgumentParser) -> None:
    for flag, _, value_type in _POLICY_FLAG_SPECS:
        command.add_argument(flag, type=value_type, default=None)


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
    analyze.set_defaults(config=None, workspace=None, include_context_block=False)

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
    preflight.add_argument(
        "--socket",
        type=Path,
        default=None,
        help="Send preflight request to a running local daemon Unix socket",
    )
    preflight.add_argument(
        "--url",
        default=None,
        help="Send preflight request to a running local daemon URL (http://127.0.0.1:PORT)",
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
    return root


def main(argv: list[str] | None = None) -> int:
    root_parser = parser()
    args = root_parser.parse_args(argv)
    try:
        if args.command == "serve":
            return _cmd_serve(args, root_parser)
        if args.command == "train":
            output = _cmd_train(args, root_parser)
        elif args.command == "evaluate":
            output = _cmd_evaluate(args)
        else:
            output = _cmd_preflight(args, root_parser)
    except (ConfigError, DatasetError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False))
    return 0
