"""CLI output is JSON on stdout (or context block for preflight); errors go to stderr."""

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

from windup_gate.config import ConfigError, GateConfig, SpecialistConfig, build_gate, load_config
from windup_gate.data import DatasetError
from windup_gate.evaluation import evaluate
from windup_gate.policy import Policy
from windup_gate.specialists.intent import ModelError
from windup_gate.training import train, train_calibrated
from windup_gate.types import Decision, Request, serialize_decision


def format_context_block(decision: Decision) -> str:
    """Format an enrich decision's context items for prompt injection."""
    if decision.route != "enrich" or not decision.context:
        return ""
    lines = ["[windup-gate context]"]
    for item in decision.context:
        header = f"- ({item.kind}, source={item.source}"
        if item.path:
            location = item.path
            if item.start_line is not None:
                end = item.end_line if item.end_line is not None else item.start_line
                location = f"{location}:{item.start_line}-{end}"
            header += f", path={location}"
        if item.score is not None:
            header += f", score={item.score:.3f}"
        header += ")"
        lines.append(header)
        if item.content:
            lines.append(item.content)
    lines.append("[/windup-gate context]")
    return "\n".join(lines)


def _report_decision_error(decision: Decision) -> None:
    if decision.error:
        handler = decision.handler or "specialist"
        print(f"Specialist '{handler}' unavailable: {decision.error}", file=sys.stderr)


def _policy_with_overrides(base: Policy, args: argparse.Namespace) -> Policy:
    overrides: dict[str, Any] = {}
    for key in (
        "min_score",
        "min_margin",
        "enrich_min_score",
        "enrich_min_margin",
        "max_chars",
        "max_context_chars",
        "max_context_items",
    ):
        value = getattr(args, key, None)
        if value is not None:
            overrides[key] = value
    if not overrides:
        return base
    for solve_key, enrich_key in (
        ("min_score", "enrich_min_score"),
        ("min_margin", "enrich_min_margin"),
    ):
        if solve_key in overrides and enrich_key not in overrides:
            base_enrich = getattr(base, enrich_key)
            if base_enrich is not None and base_enrich > overrides[solve_key]:
                overrides[enrich_key] = overrides[solve_key]
    return replace(base, **overrides)


def _config_for_preflight(args: argparse.Namespace) -> GateConfig:
    base = load_config(args.config) if args.config else GateConfig()
    router_model = args.model if args.model is not None else base.router_model
    policy = _policy_with_overrides(base.policy, args)
    specialists = list(base.specialists)
    if args.language_model is not None:
        specialists = [spec for spec in specialists if spec.label != "detect_language"]
        specialists.append(
            SpecialistConfig(
                label="detect_language",
                kind="windup_language",
                enabled=True,
                model=args.language_model,
            )
        )
    return GateConfig(router_model=router_model, policy=policy, specialists=tuple(specialists))


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="windup-gate")
    commands = root.add_subparsers(dest="command", required=True)

    fit = commands.add_parser("train", help="Train on the train JSONL split only")
    fit.add_argument("--data", type=Path, default=Path("data/demo"))
    fit.add_argument("--output", type=Path, default=Path("models/intent.joblib"))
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
    analyze.add_argument("--target-text")
    analyze.add_argument("--requires-history", action="store_true")
    analyze.add_argument("--max-chars", type=int, default=20_000)
    analyze.add_argument(
        "--language-model",
        type=Path,
        help="Trusted local Wind-Up language weights; upstream source must be on PYTHONPATH",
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
    preflight.add_argument("--min-score", type=float, default=None)
    preflight.add_argument("--min-margin", type=float, default=None)
    preflight.add_argument("--enrich-min-score", type=float, default=None)
    preflight.add_argument("--enrich-min-margin", type=float, default=None)
    preflight.add_argument("--max-chars", type=int, default=None)
    preflight.add_argument("--max-context-chars", type=int, default=None)
    preflight.add_argument("--max-context-items", type=int, default=None)
    preflight.add_argument(
        "--include-context-block",
        action="store_true",
        help="Include formatted 'context_block' field in JSON output",
    )
    preflight.add_argument(
        "--format",
        choices=("json", "context"),
        default="json",
        help="Output pure decision JSON (default) or only the formatted context block",
    )

    report = commands.add_parser("evaluate", help="Evaluate held-out intent classification")
    report.add_argument("--data", type=Path, default=Path("data/demo"))
    report.add_argument("--split", choices=("validation", "test"), default="validation")
    report.add_argument("--output", type=Path)
    for command in (analyze, report):
        command.add_argument(
            "--model",
            type=Path,
            default=Path("models/intent.joblib"),
            help="Trusted local joblib artifact only",
        )
        command.add_argument("--min-score", type=float, default=0.6)
        command.add_argument("--min-margin", type=float, default=0.15)
    return root


def _run_gate_command(config: GateConfig, request: Request) -> Decision:
    gate, router_error = build_gate(config)
    if router_error is not None:
        print(f"Model unavailable: {router_error}", file=sys.stderr)
    decision = gate.analyze(request)
    _report_decision_error(decision)
    return decision


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "train":
            if args.calibrated:
                folds = 5 if args.folds is None else args.folds
                output: Any = train_calibrated(args.data, args.output, seed=args.seed, folds=folds)
            else:
                if args.folds is not None:
                    raise ValueError("--folds can only be used with --calibrated")
                output = train(args.data, args.output, seed=args.seed)
        elif args.command == "evaluate":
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
        elif args.command == "preflight":
            config = _config_for_preflight(args)
            request = Request(
                text=args.text,
                target_text=args.target_text,
                requires_history=args.requires_history,
                workspace=args.workspace,
            )
            decision = _run_gate_command(config, request)
            if args.format == "context":
                block = format_context_block(decision)
                if block:
                    print(block)
                return 0
            output = serialize_decision(decision)
            if args.include_context_block:
                block = format_context_block(decision)
                output["context_block"] = block or None
        else:
            specialists = (
                (
                    SpecialistConfig(
                        label="detect_language",
                        kind="windup_language",
                        enabled=True,
                        model=args.language_model,
                    ),
                )
                if args.language_model
                else ()
            )
            config = GateConfig(
                router_model=args.model,
                policy=Policy(
                    min_score=args.min_score,
                    min_margin=args.min_margin,
                    max_chars=args.max_chars,
                ),
                specialists=specialists,
            )
            request = Request(
                text=args.text,
                target_text=args.target_text,
                requires_history=args.requires_history,
            )
            decision = _run_gate_command(config, request)
            output = serialize_decision(decision)
    except (ConfigError, DatasetError, ModelError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False))
    return 0
