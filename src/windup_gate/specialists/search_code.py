"""Read-only enrich specialist that searches file names and contents in a workspace.

It never modifies the workspace and never calls external services. Sensitive files
(``.env*``, private keys, ``data/private/``) and symlinks escaping the workspace are
always excluded. Returned snippets are redacted for common secret patterns.

The search query is extracted from ``request.text`` by tokenizing it into
identifier-like terms (or taken from ``request.extra["query"]`` if provided),
so natural-language prompts like "gdzie jest calculate_sum?" work.
"""

import os
import re
import time
from dataclasses import dataclass
from pathlib import Path

from windup_gate.specialists.base import SpecialistInputError
from windup_gate.specialists.workspace import is_ignored_relpath, is_within_workspace
from windup_gate.telemetry import redact_text
from windup_gate.types import ContextItem, Request, SpecialistMode, SpecialistOutcome

SOURCE = "search_code"
MODEL_VERSION = "search-code-v2"
DEFAULT_MAX_RESULTS = 5
DEFAULT_MAX_CHARS_PER_RESULT = 500
DEFAULT_CONTEXT_RADIUS_LINES = 3
DEFAULT_MAX_FILE_SIZE_BYTES = 100_000
MIN_CHARS_PER_RESULT = 4  # Minimum to allow safe truncation with ellipsis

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

# Common Polish and English stop words to filter out of search queries
_STOP_WORDS = frozenset(
    {
        # Polish
        "a",
        "i",
        "w",
        "z",
        "o",
        "u",
        "na",
        "do",
        "po",
        "za",
        "od",
        "przy",
        "przez",
        "dla",
        "bez",
        "pod",
        "nad",
        "między",
        "przed",
        "oraz",
        "lub",
        "albo",
        "że",
        "który",
        "która",
        "które",
        "którzy",
        "ten",
        "ta",
        "to",
        "te",
        "ci",
        "swoj",
        "swój",
        "swoja",
        "swoje",
        "mój",
        "moje",
        "moja",
        "twój",
        "twoje",
        "twoja",
        "jego",
        "jej",
        "ich",
        "nasz",
        "nasze",
        "nasza",
        "wasz",
        "wasze",
        "wasza",
        "gdzie",
        "kiedy",
        "jak",
        "dlaczego",
        "co",
        "kto",
        "czy",
        "nie",
        "tak",
        "jest",
        "są",
        "był",
        "była",
        "było",
        "byli",
        "będzie",
        "będą",
        "będę",
        "będziesz",
        "mamy",
        "macie",
        "mają",
        "można",
        "należy",
        "trzeba",
        "chcieć",
        "chcę",
        "chcesz",
        "chce",
        "chcemy",
        "chcecie",
        "chcą",
        "musieć",
        "muszę",
        "musisz",
        "musi",
        "musimy",
        "musicie",
        "muszą",
        "pomoż",
        "pomóc",
        "pomogę",
        "proszę",
        "dziękuję",
        "dzięki",
        "hej",
        "cześć",
        "witaj",
        "siema",
        # English
        "an",
        "the",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "have",
        "has",
        "had",
        "does",
        "did",
        "will",
        "would",
        "could",
        "should",
        "may",
        "might",
        "must",
        "shall",
        "can",
        "of",
        "in",
        "for",
        "with",
        "on",
        "at",
        "by",
        "from",
        "as",
        "into",
        "through",
        "during",
        "before",
        "after",
        "above",
        "below",
        "up",
        "down",
        "out",
        "off",
        "over",
        "under",
        "again",
        "further",
        "then",
        "once",
        "here",
        "there",
        "when",
        "where",
        "why",
        "how",
        "all",
        "each",
        "few",
        "more",
        "most",
        "other",
        "some",
        "such",
        "no",
        "nor",
        "not",
        "only",
        "own",
        "same",
        "so",
        "than",
        "too",
        "very",
        "just",
        "now",
        "find",
        "show",
        "get",
        "give",
        "make",
        "use",
        "help",
        "please",
        "me",
        "my",
        "we",
        "our",
        "you",
        "your",
        "he",
        "she",
        "it",
        "they",
        "their",
        "this",
        "that",
        "these",
        "those",
        "what",
        "which",
        "who",
        "whom",
    }
)

# Pattern to extract identifier-like tokens (words with letters, digits, underscore)
_TOKEN_PATTERN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _require_positive_int(name: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")


def _extract_search_terms(request: Request) -> list[str]:
    """Extract search terms from the request.

    If ``request.extra["query"]`` is provided (a string or list of strings),
    use those directly. Otherwise, tokenize ``request.text`` into
    identifier-like terms, filtering out stop words and very short tokens.
    """
    extra_query = request.extra.get("query")
    if extra_query is not None:
        if isinstance(extra_query, str):
            terms = [extra_query.strip()]
        elif isinstance(extra_query, (list, tuple)):
            terms = [str(t).strip() for t in extra_query if str(t).strip()]
        else:
            terms = []
        if terms:
            return terms

    text = request.text
    if not text.strip():
        return []

    raw_tokens = _TOKEN_PATTERN.findall(text)
    terms: list[str] = []
    seen: set[str] = set()
    for token in raw_tokens:
        lower = token.lower()
        if len(token) < 3:
            continue
        if lower in _STOP_WORDS:
            continue
        if lower in seen:
            continue
        seen.add(lower)
        terms.append(token)
    return terms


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
        if self.max_chars_per_result < MIN_CHARS_PER_RESULT:
            raise ValueError(
                f"max_chars_per_result must be >= {MIN_CHARS_PER_RESULT} "
                f"to allow safe truncation, got {self.max_chars_per_result}"
            )
        _require_positive_int("context_radius_lines", self.context_radius_lines)
        _require_positive_int("max_file_size_bytes", self.max_file_size_bytes)

    def check_files(self) -> tuple[tuple[bool, str], ...]:
        """No external files are required for search_code."""
        return ()


DEFAULT_SEARCH_CODE_SETTINGS = SearchCodeSettings()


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
) -> tuple[str, int, int] | None:
    """Read a file and return (snippet, start_line, end_line) or None.

    Returns a snippet around the first match of query_lower in the file content.
    Returns None if the query is not found in the content.
    """
    try:
        if not is_within_workspace(file_path, workspace_root):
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
        return None

    # Calculate context window
    radius = settings.context_radius_lines
    start_line = max(0, match_line_idx - radius)
    end_line = min(len(lines) - 1, match_line_idx + radius)

    snippet_lines = lines[start_line : end_line + 1]
    snippet = "\n".join(snippet_lines)

    # Redact secrets from the snippet
    snippet = redact_text(snippet, redact_secrets=True, redact_paths=False)

    # Truncate if still too long (safe: max_chars_per_result >= MIN_CHARS_PER_RESULT)
    if len(snippet) > settings.max_chars_per_result:
        keep = settings.max_chars_per_result - 3
        snippet = snippet[:keep] + "..."

    return (snippet, start_line + 1, end_line + 1)


def _score_file_name(file_name: str, query_lower: str) -> float:
    """Score a file name match against a single query term."""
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

        terms = _extract_search_terms(request)
        if not terms:
            return SpecialistOutcome(
                specialist=self.name,
                mode=self.mode,
                accepted=False,
                reason="empty_query",
                model_version=MODEL_VERSION,
                latency_ms=(time.perf_counter() - start) * 1000,
            )
        terms_lower = [t.lower() for t in terms]

        # Collect all results: (score, rel_path, snippet, start_line, end_line)
        # Score = number of matching terms (content=2.0, name=1.0 per term)
        results: list[tuple[float, str, str, int, int]] = []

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
                if is_ignored_relpath(rel_parts):
                    continue
                if not is_within_workspace(child, workspace_root):
                    continue
                kept_dirs.append(dirname)
            dirnames[:] = kept_dirs

            for filename in sorted(filenames):
                rel_parts = (*rel_dir.parts, filename)
                if is_ignored_relpath(rel_parts):
                    continue
                file_path = current / filename
                if not is_within_workspace(file_path, workspace_root):
                    continue

                rel_path = Path(*rel_parts).as_posix()

                # Score this file against all search terms
                total_score = 0.0
                best_snippet: str | None = None
                best_start = 0
                best_end = 0
                content_matched_terms: set[int] = set()
                name_matched_terms: set[int] = set()

                for term_idx, term_lower in enumerate(terms_lower):
                    # Check content match
                    snippet_result = _read_file_snippet(
                        file_path, workspace_root, term_lower, self.settings
                    )
                    if snippet_result is not None:
                        snippet, start_line, end_line = snippet_result
                        content_matched_terms.add(term_idx)
                        # Keep the first content-match snippet as the representative
                        if best_snippet is None:
                            best_snippet = snippet
                            best_start = start_line
                            best_end = end_line
                    else:
                        # Check name match
                        name_score = _score_file_name(filename, term_lower)
                        if name_score > 0:
                            name_matched_terms.add(term_idx)

                # Compute combined score
                if content_matched_terms:
                    # Content matches are worth more: 2.0 per term
                    total_score = len(content_matched_terms) * 2.0
                    # Bonus for name matches on top of content matches
                    total_score += len(name_matched_terms) * 0.5
                elif name_matched_terms:
                    # Name-only matches: 1.0 per term
                    total_score = len(name_matched_terms) * 1.0

                if total_score > 0:
                    if best_snippet is not None:
                        results.append((total_score, rel_path, best_snippet, best_start, best_end))
                    else:
                        # Name-only match: include as file_path
                        results.append((total_score, rel_path, "", 0, 0))

        if not results:
            return SpecialistOutcome(
                specialist=self.name,
                mode=self.mode,
                accepted=False,
                reason="no_code_match",
                model_version=MODEL_VERSION,
                latency_ms=(time.perf_counter() - start) * 1000,
            )

        # Sort by score (descending), then by path for determinism
        results.sort(key=lambda x: (-x[0], x[1]))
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
