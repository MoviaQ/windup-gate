"""Enrich specialist that suggests local catalog tools as context for the caller's LLM.

It never executes a tool. Each match becomes one ``tool_hint`` context item; the
item score is the number of matched catalog keywords, not a probability.
"""

import hashlib
import math
import time
from pathlib import Path

from windup_gate.specialists.base import SpecialistRuntimeError
from windup_gate.tools import Tool, ToolSelector, parse_catalog
from windup_gate.types import ContextItem, Request, SpecialistMode, SpecialistOutcome

DEFAULT_THRESHOLD = 0.5
DEFAULT_MAX_CANDIDATES = 3
SOURCE = "tool_hints"


def _hint_text(tool: Tool) -> str:
    return f"{tool.id} ({tool.name}): {tool.description}"


class ToolHintsSpecialist:
    name: str = "tool_hints"
    mode: SpecialistMode = "enrich"

    def __init__(
        self,
        catalog_path: Path,
        *,
        threshold: float = DEFAULT_THRESHOLD,
        max_candidates: int = DEFAULT_MAX_CANDIDATES,
    ):
        if (
            isinstance(threshold, bool)
            or not isinstance(threshold, (int, float))
            or not math.isfinite(threshold)
            or threshold <= 0
        ):
            raise ValueError("threshold must be a finite number greater than 0")
        if isinstance(max_candidates, bool) or not isinstance(max_candidates, int):
            raise ValueError("max_candidates must be a positive integer")
        if max_candidates < 1:
            raise ValueError("max_candidates must be a positive integer")
        self.catalog_path = Path(catalog_path)
        self.threshold = float(threshold)
        self.max_candidates = max_candidates
        self._selector: ToolSelector | None = None
        self._tools: dict[str, Tool] = {}
        self._model_version = ""

    def can_handle(self, request: Request) -> str | None:
        return None

    def _load(self) -> ToolSelector:
        if self._selector is not None:
            return self._selector
        try:
            raw = self.catalog_path.read_bytes()
            tools = parse_catalog(raw.decode("utf-8"), source=str(self.catalog_path))
            selector = ToolSelector(
                tools, threshold=self.threshold, max_candidates=self.max_candidates
            )
        except (OSError, ValueError) as exc:
            raise SpecialistRuntimeError(
                f"Cannot load tool catalog {self.catalog_path}: {exc}"
            ) from exc
        self._tools = {tool.id: tool for tool in tools}
        self._model_version = f"tool-catalog-sha256-{hashlib.sha256(raw).hexdigest()}"
        self._selector = selector
        return selector

    def run(self, request: Request) -> SpecialistOutcome:
        start = time.perf_counter()
        selection = self._load().select(request.text)
        latency_ms = (time.perf_counter() - start) * 1000
        if selection.abstained:
            return SpecialistOutcome(
                specialist=self.name,
                mode=self.mode,
                accepted=False,
                reason=selection.reason,
                model_version=self._model_version,
                latency_ms=latency_ms,
            )
        context = tuple(
            ContextItem(
                kind="tool_hint",
                source=SOURCE,
                content=_hint_text(self._tools[candidate.tool_id]),
                score=candidate.score,
            )
            for candidate in selection.candidates
        )
        return SpecialistOutcome(
            specialist=self.name,
            mode=self.mode,
            accepted=True,
            reason=selection.reason,
            model_version=self._model_version,
            context=context,
            latency_ms=latency_ms,
        )
