"""Collision-proof context block formatting shared by CLI and MCP server."""

import re

from windup_gate.telemetry import redact_text
from windup_gate.types import Decision

_BACKTICK_RUN = re.compile(r"`+")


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
