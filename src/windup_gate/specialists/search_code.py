"""Read-only enrich specialist that searches file names and contents in a workspace.

It never modifies the workspace and never calls external services. Sensitive files
(``.env*``, private keys, ``data/private/``) and symlinks escaping the workspace are
always excluded. Returned snippets are redacted for common secret patterns.
"""

import fnmatch
import os
import time
from dataclasses import dataclass
from pathlib import Path

from windup_gate.specialists.base import SpecialistInputError
from windup_gate.telemetry import redact_text
from windup_gate.types import ContextItem, Request, SpecialistMode, SpecialistOutcome

SOURCE = "search_code"
MODEL_VERSION = "search-code-v1"
DEFAULT_MAX_RESULTS = 5
DEFAULT_MAX_CHARS_PER_RESULT = 500
DEFAULT_CONTEXT_RADIUS_LINES = 3
DEFAULT_MAX_FILE_SIZE_BYTES = 100_000

_IGNORED_DIRS = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".pyright",
        "dist",
        "build",
        ".tox",
        ".eggs",
    }
)
_SENSITIVE_NAME_PATTERNS = (
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*.kdbx",
    "id_rsa*",
    "id_ed25519*",
    "credentials.json",
    "secrets.json",
    "*.secret",
)
# File extensions that are safe to read as text (skip binary files)
_TEXT_EXTENSIONS = frozenset(
    {
        ".py",
        ".js",
        ".ts",
        ".tsx",
        ".jsx",
        ".java",
        ".go",
        ".rs",
        ".c",
        ".h",
        ".cpp",
        ".hpp",
        ".cs",
        ".rb",
        ".php",
        ".swift",
        ".kt",
        ".scala",
        ".sh",
        ".bash",
        ".zsh",
        ".fish",
        ".ps1",
        ".sql",
        ".html",
        ".htm",
        ".css",
        ".scss",
        ".sass",
        ".less",
        ".xml",
        ".json",
        ".yaml",
        ".yml",
        ".toml",
        ".ini",
        ".cfg",
        ".conf",
        ".md",
        ".rst",
        ".txt",
        ".log",
        ".csv",
        ".tsv",
    }
)


def _require_positive_int(name: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")


@dataclass(frozen=True)
class SearchCodeSettings:
    """Validated limits for ``SearchCodeSpecialist``."""

    max_results: int = DEFAULT_MAX_RESULTS
    max_chars_per_result: int = DEFAULT_MAX_CHARS_PER_RESULT
    context_radius_lines: int = DEFAULT_CONTEXT_RADIUS_LINES
    max_file_size_bytes: int = DEFAULT_MAX_FILE_SIZE_BYTES

    def __post_init__(self) -> None:
        _require_positive_int("max_results", self.max_results)
        _require_positive_int("max_chars_per_result", self.max_chars_per_result)
        _require_positive_int("context_radius_lines", self.context_radius_lines)
        _require_positive_int("max_file_size_bytes", self.max_file_size_bytes)

    def check_files(self) -> tuple[tuple[bool, str], ...]:
        """No external files are required for search_code."""
        return ()


DEFAULT_SEARCH_CODE_SETTINGS = SearchCodeSettings()


def _is_ignored_relpath(rel_parts: tuple[str, ...]) -> bool:
    if not rel_parts:
        return True
    if any(part in _IGNORED_DIRS for part in rel_parts):
        return True
    lowered = tuple(part.lower() for part in rel_parts)
    # Exclude data/private and everything inside it.
    for index in range(len(lowered) - 1):
        if lowered[index] == "data" and lowered[index + 1] == "private":
            return True
    name = lowered[-1]
    return any(fnmatch.fnmatchcase(name, pattern) for pattern in _SENSITIVE_NAME_PATTERNS)


def _is_within_workspace(candidate: Path, workspace_root: Path) -> bool:
    try:
        resolved = candidate.resolve(strict=True)
    except OSError:
        return False
    return resolved == workspace_root or resolved.is_relative_to(workspace_root)


def _is_text_file(file_path: Path) -> bool:
    """Check if a file is likely safe to read as text."""
    suffix = file_path.suffix.lower()
    if suffix in _TEXT_EXTENSIONS:
        return True
    # Also allow files without extension but with common text names
    if not suffix:
        name = file_path.name.lower()
        return name in {"makefile", "dockerfile", "readme", "license", "changelog"}
    return False


def _read_file_snippet(
    file_path: Path,
    workspace_root: Path,
    query_lower: str,
    settings: SearchCodeSettings,
) -> tuple[str, int, int, float] | None:
    """Read a file and return (snippet, start_line, end_line, score) or None.

    Returns a snippet around the first match of query_lower in the file content,
    or None if the query is not found in the content.
    """
    try:
        if not _is_within_workspace(file_path, workspace_root):
            return None
        if not file_path.is_file():
            return None
        stat = file_path.stat()
        if stat.st_size > settings.max_file_size_bytes:
            return None
        if not _is_text_file(file_path):
            return None
        content = file_path.read_text(encoding="utf-8", errors="replace")
    except (OSError, UnicodeError):
        return None

    lines = content.splitlines()
    if not lines:
        return None

    # Find the first line containing the query (case-insensitive)
    match_line_idx = -1
    for idx, line in enumerate(lines):
        if query_lower in line.lower():
            match_line_idx = idx
            break

    if match_line_idx < 0:
        # Query not found in content — return None (caller handles name-only matches)
        return None

    score = 1.0  # Full score for content match

    # Calculate context window
    radius = settings.context_radius_lines
    start_line = max(0, match_line_idx - radius)
    end_line = min(len(lines) - 1, match_line_idx + radius)

    snippet_lines = lines[start_line : end_line + 1]
    snippet = "\n".join(snippet_lines)

    # Redact secrets from the snippet
    snippet = redact_text(snippet, redact_secrets=True, redact_paths=False)

    # Truncate if still too long
    if len(snippet) > settings.max_chars_per_result:
        snippet = snippet[: settings.max_chars_per_result - 3] + "..."

    return (snippet, start_line + 1, end_line + 1, score)


def _score_file_name(file_name: str, query_lower: str) -> float:
    """Score a file name match against the query."""
    name_lower = file_name.lower()
    if query_lower == name_lower:
        return 1.0
    if query_lower in name_lower:
        # Bonus for matching at word boundaries
        if (
            name_lower.startswith(query_lower)
            or f"_{query_lower}" in name_lower
            or f"-{query_lower}" in name_lower
            or f".{query_lower}" in name_lower
        ):
            return 0.8
        return 0.6
    return 0.0


class SearchCodeSpecialist:
    """Read-only enrich specialist that searches file names and contents locally."""

    name: str = SOURCE
    mode: SpecialistMode = "enrich"

    def __init__(self, settings: SearchCodeSettings = DEFAULT_SEARCH_CODE_SETTINGS) -> None:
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

        query = request.text.strip()
        if not query:
            return SpecialistOutcome(
                specialist=self.name,
                mode=self.mode,
                accepted=False,
                reason="empty_query",
                model_version=MODEL_VERSION,
                latency_ms=(time.perf_counter() - start) * 1000,
            )
        query_lower = query.lower()

        results: list[tuple[float, str, str, int, int]] = []
        # Each entry: (score, rel_path, snippet, start_line, end_line)

        for dirpath, dirnames, filenames in os.walk(workspace_root, followlinks=False):
            current = Path(dirpath)
            rel_dir = current.relative_to(workspace_root)

            # Filter directories in-place
            kept_dirs: list[str] = []
            for dirname in sorted(dirnames):
                child = current / dirname
                rel_parts = (*rel_dir.parts, dirname)
                if child.is_symlink():
                    continue
                if _is_ignored_relpath(rel_parts):
                    continue
                if not _is_within_workspace(child, workspace_root):
                    continue
                kept_dirs.append(dirname)
            dirnames[:] = kept_dirs

            for filename in sorted(filenames):
                rel_parts = (*rel_dir.parts, filename)
                if _is_ignored_relpath(rel_parts):
                    continue
                file_path = current / filename
                if not _is_within_workspace(file_path, workspace_root):
                    continue

                rel_path = Path(*rel_parts).as_posix()

                # Score file name match
                name_score = _score_file_name(filename, query_lower)

                # Try to read content and find matches
                snippet_result = _read_file_snippet(
                    file_path, workspace_root, query_lower, self.settings
                )

                if snippet_result is not None:
                    snippet, start_line, end_line, content_score = snippet_result
                    # Content matched — use content score (1.0)
                    results.append((content_score, rel_path, snippet, start_line, end_line))
                elif name_score > 0:
                    # File name matched but content didn't — include as file_path
                    results.append((name_score, rel_path, "", 0, 0))

                # Early exit if we have enough results
                if len(results) >= self.settings.max_results * 2:
                    break

        if not results:
            return SpecialistOutcome(
                specialist=self.name,
                mode=self.mode,
                accepted=False,
                reason="no_code_match",
                model_version=MODEL_VERSION,
                latency_ms=(time.perf_counter() - start) * 1000,
            )

        # Sort by score (descending) and take top results
        results.sort(key=lambda x: x[0], reverse=True)
        top_results = results[: self.settings.max_results]

        items: list[ContextItem] = []
        for score, rel_path, snippet, start_line, end_line in top_results:
            if snippet:
                items.append(
                    ContextItem(
                        kind="file_slice",
                        source=SOURCE,
                        path=rel_path,
                        start_line=start_line if start_line > 0 else None,
                        end_line=end_line if end_line > 0 else None,
                        content=snippet,
                        score=score,
                    )
                )
            else:
                # Name-only match: return just the file path
                items.append(
                    ContextItem(
                        kind="file_path",
                        source=SOURCE,
                        path=rel_path,
                        content=rel_path,
                        score=score,
                    )
                )

        latency_ms = (time.perf_counter() - start) * 1000
        return SpecialistOutcome(
            specialist=self.name,
            mode=self.mode,
            accepted=True,
            reason="code_match",
            model_version=MODEL_VERSION,
            context=tuple(items),
            latency_ms=latency_ms,
        )
