"""Enrich specialist that suggests local catalog tools as context for the caller's LLM.

It never executes a tool. Each match becomes one ``tool_hint`` context item; the
item score is the number of matched catalog keywords, not a probability.
"""

import time
from dataclasses import dataclass
from pathlib import Path

from windup_gate.specialists.base import SpecialistRuntimeError
from windup_gate.tools import (
    DEFAULT_SELECTOR_SETTINGS,
    SelectorSettings,
    ToolSelector,
    read_catalog,
)
from windup_gate.types import ContextItem, Request, SpecialistMode, SpecialistOutcome

SOURCE = "tool_hints"


@dataclass(frozen=True)
class _LoadedCatalog:
    selector: ToolSelector
    hints: dict[str, str]
    model_version: str


class ToolHintsSpecialist:
    name: str = "tool_hints"
    mode: SpecialistMode = "enrich"

    def __init__(self, catalog_path: Path, settings: SelectorSettings = DEFAULT_SELECTOR_SETTINGS):
        self.catalog_path = Path(catalog_path)
        self.settings = settings
        self._loaded: _LoadedCatalog | None = None

    def can_handle(self, request: Request) -> str | None:
        return None

    def _load(self) -> _LoadedCatalog:
        if self._loaded is not None:
            return self._loaded
        try:
            catalog = read_catalog(self.catalog_path)
        except ValueError as exc:
            raise SpecialistRuntimeError(
                f"Cannot load tool catalog {self.catalog_path}: {exc}"
            ) from exc
        self._loaded = _LoadedCatalog(
            selector=ToolSelector(
                catalog.tools,
                threshold=self.settings.threshold,
                max_candidates=self.settings.max_candidates,
            ),
            hints={
                tool.id: f"{tool.id} ({tool.name}): {tool.description}" for tool in catalog.tools
            },
            model_version=f"tool-catalog-sha256-{catalog.sha256}",
        )
        return self._loaded

    def run(self, request: Request) -> SpecialistOutcome:
        start = time.perf_counter()
        loaded = self._load()
        selection = loaded.selector.select(request.text)
        latency_ms = (time.perf_counter() - start) * 1000
        context = tuple(
            ContextItem(
                kind="tool_hint",
                source=SOURCE,
                content=loaded.hints[candidate.tool_id],
                score=candidate.score,
            )
            for candidate in selection.candidates
        )
        return SpecialistOutcome(
            specialist=self.name,
            mode=self.mode,
            accepted=not selection.abstained,
            reason=selection.reason,
            model_version=loaded.model_version,
            context=context,
            latency_ms=latency_ms,
        )
