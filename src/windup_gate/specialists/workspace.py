"""Shared workspace filtering utilities for read-only enrich specialists.

Provides ignored-directory sets, sensitive-file name patterns, and path-safety
checks used by specialists that scan the filesystem (repo_context, search_code).
Both specialists import from here so security filters stay in sync.
"""

import fnmatch
from pathlib import Path

IGNORED_DIRS = frozenset(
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

SENSITIVE_NAME_PATTERNS = (
    ".env*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*.kdbx",
    "id_rsa*",
    "id_ed25519*",
    "credentials*.json",
    "secrets*.json",
    "*.secret",
)


def is_ignored_relpath(rel_parts: tuple[str, ...]) -> bool:
    """Return True if a relative path should be excluded from scanning."""
    if not rel_parts:
        return True
    if any(part in IGNORED_DIRS for part in rel_parts):
        return True
    lowered = tuple(part.lower() for part in rel_parts)
    # Exclude data/private and everything inside it.
    for index in range(len(lowered) - 1):
        if lowered[index] == "data" and lowered[index + 1] == "private":
            return True
    name = lowered[-1]
    return any(fnmatch.fnmatchcase(name, pattern) for pattern in SENSITIVE_NAME_PATTERNS)


def is_within_workspace(candidate: Path, workspace_root: Path) -> bool:
    """Return True if candidate resolves inside workspace_root (fail-closed)."""
    try:
        resolved = candidate.resolve(strict=True)
    except OSError:
        return False
    return resolved == workspace_root or resolved.is_relative_to(workspace_root)
