"""Deterministic tool selection over a small, explicit local catalog.

This module only suggests catalog IDs. It never executes a tool, calls an API or
marks a task as completed.
"""

import hashlib
import json
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from windup_gate.text import NEGATION_MARKERS, normalized_text, previous_token


@dataclass(frozen=True)
class Tool:
    id: str
    name: str
    description: str
    keywords: tuple[str, ...]


@dataclass(frozen=True)
class ToolQuery:
    id: str
    text: str
    needed: tuple[str, ...]
    source: str
    split: str


@dataclass(frozen=True)
class ToolCandidate:
    tool_id: str
    score: float
    matched_keywords: tuple[str, ...]


@dataclass(frozen=True)
class ToolSelection:
    request: str
    candidates: tuple[ToolCandidate, ...]
    abstained: bool
    reason: str


DEFAULT_THRESHOLD = 0.5
DEFAULT_MAX_CANDIDATES = 3


def _require_positive_finite(name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number greater than 0")
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be a finite number greater than 0") from exc
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{name} must be a finite number greater than 0")
    return number


def _require_positive_int(name: str, value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


@dataclass(frozen=True)
class SelectorSettings:
    """Validated parameters shared by direct callers and ``ToolSelector``."""

    threshold: float = DEFAULT_THRESHOLD
    max_candidates: int = DEFAULT_MAX_CANDIDATES

    def __post_init__(self) -> None:
        object.__setattr__(self, "threshold", _require_positive_finite("threshold", self.threshold))
        object.__setattr__(
            self, "max_candidates", _require_positive_int("max_candidates", self.max_candidates)
        )


DEFAULT_SELECTOR_SETTINGS = SelectorSettings()


@dataclass(frozen=True)
class Catalog:
    tools: tuple[Tool, ...]
    sha256: str


def read_catalog(path: Path) -> Catalog:
    """Read and validate a catalog file, hashing exactly the bytes that were parsed."""
    try:
        raw = Path(path).read_bytes()
        text = raw.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"Cannot read tool catalog {path}: {exc}") from exc
    return Catalog(_parse_catalog(text, source=str(path)), hashlib.sha256(raw).hexdigest())


def load_catalog(path: Path) -> tuple[Tool, ...]:
    return read_catalog(path).tools


def _parse_catalog(text: str, *, source: str) -> tuple[Tool, ...]:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Cannot read tool catalog {source}: {exc}") from exc
    raw_tools = payload.get("tools") if isinstance(payload, dict) else None
    if not isinstance(raw_tools, list) or not raw_tools:
        raise ValueError("Tool catalog must contain a nonempty 'tools' list")
    tools: list[Tool] = []
    seen: set[str] = set()
    for raw in raw_tools:
        if not isinstance(raw, dict):
            raise ValueError("Each tool must be an object")
        fields = ("id", "name", "description")
        if any(not isinstance(raw.get(field), str) or not raw[field].strip() for field in fields):
            raise ValueError(f"Tool requires nonempty string fields {fields}")
        keywords = raw.get("keywords")
        if (
            not isinstance(keywords, list)
            or not keywords
            or any(not isinstance(keyword, str) or not keyword.strip() for keyword in keywords)
        ):
            raise ValueError(f"Tool {raw['id']!r} requires nonempty string keywords")
        if raw["id"] in seen:
            raise ValueError(f"Duplicate tool id {raw['id']!r}")
        seen.add(raw["id"])
        tools.append(
            Tool(
                id=raw["id"],
                name=raw["name"],
                description=raw["description"],
                keywords=tuple(keywords),
            )
        )
    return tuple(tools)


def load_queries(path: Path, tools: Sequence[Tool], *, split: str) -> tuple[ToolQuery, ...]:
    tool_ids = {tool.id for tool in tools}
    rows: list[ToolQuery] = []
    seen: set[str] = set()
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"Cannot read tool queries {path}: {exc}") from exc
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in {path}:{number}") from exc
        if not isinstance(raw, dict):
            raise ValueError(f"Expected an object in {path}:{number}")
        query_id = raw.get("id")
        text = raw.get("text")
        needed = raw.get("needed")
        source = raw.get("source")
        if not isinstance(query_id, str) or not query_id.strip():
            raise ValueError(f"Missing query id in {path}:{number}")
        if query_id in seen:
            raise ValueError(f"Duplicate query id {query_id!r}")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"Missing query text in {path}:{number}")
        if not isinstance(source, str) or not source.strip():
            raise ValueError(f"Missing query source in {path}:{number}")
        if not isinstance(needed, list) or any(not isinstance(item, str) for item in needed):
            raise ValueError(f"Query {query_id!r} requires a string list 'needed'")
        unknown = set(needed) - tool_ids
        if unknown:
            raise ValueError(f"Query {query_id!r} references unknown tools: {sorted(unknown)}")
        seen.add(query_id)
        rows.append(ToolQuery(query_id, text, tuple(sorted(set(needed))), source, split))
    if not rows:
        raise ValueError(f"No queries in {path}")
    return tuple(rows)


def validate_query_separation(*query_sets: tuple[str, Sequence[ToolQuery]]) -> None:
    """Reject the same normalized query text across different splits."""

    seen: dict[str, tuple[str, str]] = {}
    for split, queries in query_sets:
        for query in queries:
            key = normalized_text(query.text)
            if key in seen and seen[key][0] != split:
                other_split, other_id = seen[key]
                raise ValueError(
                    f"Query {query.id!r} repeats {other_id!r} from {other_split} across splits"
                )
            seen.setdefault(key, (split, query.id))


def _compile_keyword(keyword: str) -> re.Pattern[str] | None:
    """Compile an exact-word keyword, or a stem pattern when ending with ``*``."""
    stem_wildcard = keyword.endswith("*")
    normalized = normalized_text(keyword[:-1] if stem_wildcard else keyword)
    if not normalized:
        return None
    suffix = r"\w*" if stem_wildcard else ""
    return re.compile(rf"(?<!\w){re.escape(normalized)}{suffix}(?!\w)")


def _pattern_matches(text: str, pattern: re.Pattern[str] | None) -> bool:
    if pattern is None:
        return False
    return any(
        previous_token(text, match.start()) not in NEGATION_MARKERS
        for match in pattern.finditer(text)
    )


class ToolSelector:
    def __init__(
        self,
        tools: Sequence[Tool],
        *,
        threshold: float = DEFAULT_THRESHOLD,
        max_candidates: int = DEFAULT_MAX_CANDIDATES,
    ):
        if not tools:
            raise ValueError("tools must not be empty")
        settings = SelectorSettings(threshold, max_candidates)
        self.tools = tuple(tools)
        self.threshold = settings.threshold
        self.max_candidates = settings.max_candidates
        self._compiled: tuple[tuple[Tool, tuple[tuple[str, re.Pattern[str] | None], ...]], ...] = (
            tuple(
                (tool, tuple((keyword, _compile_keyword(keyword)) for keyword in tool.keywords))
                for tool in self.tools
            )
        )

    def select(self, request: str, *, max_candidates: int | None = None) -> ToolSelection:
        normalized = normalized_text(request)
        limit = (
            self.max_candidates
            if max_candidates is None
            else _require_positive_int("max_candidates", max_candidates)
        )
        candidates: list[ToolCandidate] = []
        for tool, compiled_keywords in self._compiled:
            matched = tuple(
                keyword
                for keyword, pattern in compiled_keywords
                if _pattern_matches(normalized, pattern)
            )
            score = float(len(matched))
            if score >= self.threshold:
                candidates.append(ToolCandidate(tool.id, score, matched))
        candidates.sort(key=lambda candidate: (-candidate.score, candidate.tool_id))
        candidates = candidates[:limit]
        if not candidates:
            return ToolSelection(
                request=request,
                candidates=(),
                abstained=True,
                reason="no_matching_tool",
            )
        return ToolSelection(
            request=request,
            candidates=tuple(candidates),
            abstained=False,
            reason="matched_keywords",
        )


def evaluate_selection(
    selector: ToolSelector,
    queries: Sequence[ToolQuery],
    *,
    k: int = 3,
) -> dict[str, Any]:
    if not queries:
        raise ValueError("queries must not be empty")
    k = _require_positive_int("k", k)
    tools_by_id = {tool.id: tool for tool in selector.tools}
    total_context = sum(len(tool.description) for tool in selector.tools)
    total_tokens = sum(len(tool.description.split()) for tool in selector.tools)
    exact = 0
    recalls: list[float] = []
    complete = 0
    candidate_counts: list[int] = []
    context_chars: list[int] = []
    context_tokens: list[int] = []
    abstentions = 0
    empty_queries = 0
    empty_correct = 0
    errors: list[dict[str, Any]] = []
    for query in queries:
        selection = selector.select(query.text, max_candidates=k)
        predicted = {candidate.tool_id for candidate in selection.candidates}
        needed = set(query.needed)
        is_exact = predicted == needed
        recall = (
            len(predicted & needed) / len(needed) if needed else (1.0 if not predicted else 0.0)
        )
        is_complete = needed <= predicted if needed else not predicted
        exact += int(is_exact)
        complete += int(is_complete)
        recalls.append(recall)
        candidate_counts.append(len(predicted))
        context_chars.append(sum(len(tools_by_id[tool_id].description) for tool_id in predicted))
        context_tokens.append(
            sum(len(tools_by_id[tool_id].description.split()) for tool_id in predicted)
        )
        abstentions += int(selection.abstained)
        if not needed:
            empty_queries += 1
            empty_correct += int(selection.abstained)
        if not is_exact:
            errors.append(
                {
                    "id": query.id,
                    "text": query.text,
                    "needed": sorted(needed),
                    "predicted": sorted(predicted),
                    "abstained": selection.abstained,
                    "candidates": [
                        {
                            "tool_id": candidate.tool_id,
                            "score": candidate.score,
                            "matched_keywords": list(candidate.matched_keywords),
                        }
                        for candidate in selection.candidates
                    ],
                }
            )
    count = len(queries)
    return {
        "count": count,
        "exact_match_rate": exact / count,
        "recall_at_k": sum(recalls) / count,
        "completeness_rate": complete / count,
        "abstention_rate": abstentions / count,
        "no_match_accuracy": empty_correct / empty_queries if empty_queries else None,
        "average_candidates": sum(candidate_counts) / count,
        "average_context_chars": sum(context_chars) / count,
        "average_context_tokens": sum(context_tokens) / count,
        "full_catalog_chars": total_context,
        "full_catalog_tokens": total_tokens,
        "context_ratio": (sum(context_chars) / count) / total_context if total_context else 0.0,
        "errors": errors,
    }


def whole_catalog_baseline(queries: Sequence[ToolQuery], tools: Sequence[Tool]) -> dict[str, Any]:
    if not queries:
        raise ValueError("queries must not be empty")
    all_ids = {tool.id for tool in tools}
    exact = sum(set(query.needed) == all_ids for query in queries)
    recalls = [
        (len(set(query.needed) & all_ids) / len(set(query.needed))) if query.needed else 0.0
        for query in queries
    ]
    empty = [query for query in queries if not query.needed]
    return {
        "count": len(queries),
        "exact_match_rate": exact / len(queries),
        "recall_at_k": sum(recalls) / len(queries),
        "completeness_rate": sum(set(query.needed) <= all_ids for query in queries) / len(queries),
        "abstention_rate": 0.0,
        "no_match_accuracy": 0.0 if empty else None,
        "average_candidates": float(len(tools)),
        "average_context_chars": float(sum(len(tool.description) for tool in tools)),
        "average_context_tokens": float(sum(len(tool.description.split()) for tool in tools)),
        "full_catalog_chars": sum(len(tool.description) for tool in tools),
        "full_catalog_tokens": sum(len(tool.description.split()) for tool in tools),
        "context_ratio": 1.0,
    }


def select_threshold(
    tools: Sequence[Tool],
    queries: Sequence[ToolQuery],
    *,
    threshold_values: Sequence[float] = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0),
    k: int = 3,
) -> dict[str, Any]:
    if not queries:
        raise ValueError("queries must not be empty")
    if not threshold_values:
        raise ValueError("threshold_values must not be empty")
    k = _require_positive_int("k", k)
    reports = []
    for threshold in threshold_values:
        selector = ToolSelector(tools, threshold=threshold)
        metrics = evaluate_selection(selector, queries, k=k)
        reports.append({"threshold": threshold, "metrics": metrics})
    best = max(
        reports,
        key=lambda item: (
            item["metrics"]["exact_match_rate"],
            item["metrics"]["completeness_rate"],
            item["metrics"]["recall_at_k"],
            -item["metrics"]["average_candidates"],
            item["threshold"],
        ),
    )
    return {"selected": best, "candidates": reports}
