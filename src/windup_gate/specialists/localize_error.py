import os
import re
import time
from dataclasses import dataclass
from pathlib import Path

from windup_gate.specialists.base import SpecialistInputError
from windup_gate.specialists.workspace import is_ignored_relpath, is_within_workspace
from windup_gate.telemetry import redact_text
from windup_gate.types import ContextItem, Request, SpecialistMode, SpecialistOutcome

SOURCE = "localize_error"
MODEL_VERSION = "localize-error-v1"
DEFAULT_MAX_RESULTS = 5
DEFAULT_CONTEXT_RADIUS_LINES = 5
DEFAULT_MAX_FILE_SIZE_BYTES = 200_000

_FRAME_PATTERN = re.compile(r"""File ["']([^"'\r\n]+)["'], line (\d+), in ([^\r\n]+)""")
_EXCEPTION_PATTERN = re.compile(r"^((?:[A-Za-z_][A-Za-z0-9_]*\.)*[A-Z][A-Za-z0-9_]*)(?::.*)?$")
_CHAIN_MARKERS = (
    "Traceback ",
    "During handling ",
    "The above exception ",
)


def _require_positive_int(name: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")


@dataclass(frozen=True)
class LocalizeErrorSettings:
    max_results: int = DEFAULT_MAX_RESULTS
    context_radius_lines: int = DEFAULT_CONTEXT_RADIUS_LINES
    max_file_size_bytes: int = DEFAULT_MAX_FILE_SIZE_BYTES

    def __post_init__(self) -> None:
        _require_positive_int("max_results", self.max_results)
        _require_positive_int("context_radius_lines", self.context_radius_lines)
        _require_positive_int("max_file_size_bytes", self.max_file_size_bytes)

    def check_files(self) -> tuple[tuple[bool, str], ...]:
        return ()


DEFAULT_LOCALIZE_ERROR_SETTINGS = LocalizeErrorSettings()


def _extract_frames(text: str) -> list[tuple[str, int, str]]:
    return [
        (match.group(1), int(match.group(2)), match.group(3).strip())
        for match in _FRAME_PATTERN.finditer(text)
    ]


def _extract_exception_name(text: str) -> str | None:
    matches = list(_FRAME_PATTERN.finditer(text))
    if not matches:
        return None
    tail = text[matches[-1].end() :]
    for raw_line in tail.splitlines():
        line = raw_line.rstrip("\r")
        if not line or line[0].isspace():
            continue
        if line.startswith(_CHAIN_MARKERS):
            continue
        match = _EXCEPTION_PATTERN.match(line)
        if match:
            return match.group(1)
        break
    return None


def _lexical_relative_parts(
    candidate: Path, workspace_root: Path, raw: Path
) -> tuple[str, ...] | None:
    normalized = Path(os.path.normpath(str(candidate)))
    for path in (normalized, raw):
        try:
            relative = path.relative_to(workspace_root)
        except ValueError:
            continue
        parts = tuple(part for part in relative.parts if part not in ("", "."))
        if parts:
            return parts
    return None


def _resolve_local_frame(
    raw_path: str, workspace_root: Path
) -> tuple[Path, tuple[str, ...]] | None:
    if "\0" in raw_path or not raw_path.strip():
        return None
    raw = Path(raw_path)
    candidate = raw if raw.is_absolute() else workspace_root / raw
    if not is_within_workspace(candidate, workspace_root):
        return None
    try:
        resolved = candidate.resolve(strict=True)
    except OSError:
        return None
    if not resolved.is_relative_to(workspace_root):
        return None
    relative_parts = resolved.relative_to(workspace_root).parts
    if not relative_parts or is_ignored_relpath(relative_parts):
        return None
    lexical_parts = _lexical_relative_parts(candidate, workspace_root, raw)
    if lexical_parts is not None and is_ignored_relpath(lexical_parts):
        return None
    if is_ignored_relpath((Path(raw_path).name,)):
        return None
    if not resolved.is_file():
        return None
    return resolved, relative_parts


def _build_context_item(
    file_path: Path,
    relative_parts: tuple[str, ...],
    line_number: int,
    function: str,
    exception_name: str | None,
    settings: LocalizeErrorSettings,
) -> ContextItem | None:
    try:
        if file_path.stat().st_size > settings.max_file_size_bytes:
            return None
        content = file_path.read_text(encoding="utf-8", errors="replace")
    except (OSError, UnicodeError):
        return None
    lines = content.splitlines()
    if line_number < 1 or line_number > len(lines):
        return None
    radius = settings.context_radius_lines
    start_line = max(1, line_number - radius)
    end_line = min(len(lines), line_number + radius)
    header = f"Exception: {exception_name or 'unknown'} at line {line_number} in {function}"
    numbered = "\n".join(
        f"{number}: {lines[number - 1]}" for number in range(start_line, end_line + 1)
    )
    snippet = redact_text(f"{header}\n{numbered}", redact_secrets=True, redact_paths=False)
    return ContextItem(
        kind="file_slice",
        source=SOURCE,
        path=Path(*relative_parts).as_posix(),
        start_line=start_line,
        end_line=end_line,
        content=snippet,
    )


def _abstain(specialist: str, mode: SpecialistMode, reason: str, start: float) -> SpecialistOutcome:
    return SpecialistOutcome(
        specialist=specialist,
        mode=mode,
        accepted=False,
        reason=reason,
        model_version=MODEL_VERSION,
        latency_ms=(time.perf_counter() - start) * 1000,
    )


class LocalizeErrorSpecialist:
    name: str = SOURCE
    mode: SpecialistMode = "enrich"

    def __init__(self, settings: LocalizeErrorSettings = DEFAULT_LOCALIZE_ERROR_SETTINGS) -> None:
        self.settings = settings

    def can_handle(self, request: Request) -> str | None:
        if request.workspace is None:
            return "workspace_required"
        if not request.workspace.is_dir():
            return "workspace_not_found"
        return None

    def run(self, request: Request) -> SpecialistOutcome:
        start = time.perf_counter()
        if request.workspace is None:
            raise SpecialistInputError("workspace_required")
        try:
            workspace_root = request.workspace.resolve(strict=True)
        except OSError as exc:
            raise SpecialistInputError("workspace_not_found") from exc
        if not workspace_root.is_dir():
            raise SpecialistInputError("workspace_not_found")

        sources = [request.text]
        if request.target_text:
            sources.append(request.target_text)
        frames: list[tuple[str, int, str, str | None]] = []
        for source in sources:
            source_frames = _extract_frames(source)
            if not source_frames:
                continue
            source_exception = _extract_exception_name(source)
            frames.extend(
                (raw_path, line_number, function, source_exception)
                for raw_path, line_number, function in source_frames
            )
        if not frames:
            return _abstain(self.name, self.mode, "no_traceback", start)

        items: list[ContextItem] = []
        seen: set[tuple[tuple[str, ...], int]] = set()
        for raw_path, line_number, function, exception_name in frames:
            local = _resolve_local_frame(raw_path, workspace_root)
            if local is None:
                continue
            file_path, relative_parts = local
            key = (relative_parts, line_number)
            if key in seen:
                continue
            item = _build_context_item(
                file_path,
                relative_parts,
                line_number,
                function,
                exception_name,
                self.settings,
            )
            if item is None:
                continue
            seen.add(key)
            items.append(item)
            if len(items) >= self.settings.max_results:
                break

        if not items:
            return _abstain(self.name, self.mode, "no_local_frames", start)
        return SpecialistOutcome(
            specialist=self.name,
            mode=self.mode,
            accepted=True,
            reason="local_frames_found",
            model_version=MODEL_VERSION,
            context=tuple(items),
            latency_ms=(time.perf_counter() - start) * 1000,
        )
