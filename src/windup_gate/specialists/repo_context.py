"""Read-only enrich specialist returning a compact repository map and optional Git context.

It never modifies the workspace and never calls external services. Sensitive files
(``.env*``, private keys, ``data/private/``) and symlinks escaping the workspace are
always excluded.
"""

import fnmatch
import math
import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from windup_gate.specialists.base import SpecialistInputError, SpecialistRuntimeError
from windup_gate.types import ContextItem, Request, SpecialistMode, SpecialistOutcome

SOURCE = "repo_context"
MODEL_VERSION = "repo-context-v1"
DEFAULT_MAX_DEPTH = 4
DEFAULT_MAX_FILES = 120
DEFAULT_INCLUDE_GIT = True
DEFAULT_TIMEOUT_SEC = 2.0
_MAX_GIT_STATUS_LINES = 30
_MAX_GIT_DIFF_FILES = 30
_MAX_GIT_COMMITS = 5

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


def _require_positive_int(name: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")


def _require_positive_float(name: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite positive number")
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be a finite positive number") from exc
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{name} must be a finite positive number")


@dataclass(frozen=True)
class RepoContextSettings:
    """Validated limits for ``RepoContextSpecialist``."""

    max_depth: int = DEFAULT_MAX_DEPTH
    max_files: int = DEFAULT_MAX_FILES
    include_git: bool = DEFAULT_INCLUDE_GIT
    timeout_sec: float = DEFAULT_TIMEOUT_SEC

    def __post_init__(self) -> None:
        _require_positive_int("max_depth", self.max_depth)
        _require_positive_int("max_files", self.max_files)
        if not isinstance(self.include_git, bool):
            raise ValueError("include_git must be a boolean")
        _require_positive_float("timeout_sec", self.timeout_sec)
        object.__setattr__(self, "timeout_sec", float(self.timeout_sec))

    def check_files(self) -> tuple[tuple[bool, str], ...]:
        """No external files are required for repo_context."""
        return ()


DEFAULT_REPO_CONTEXT_SETTINGS = RepoContextSettings()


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


def _run_git(
    workspace_root: Path, args: tuple[str, ...], timeout_sec: float
) -> subprocess.CompletedProcess[str]:
    git_bin = shutil.which("git")
    if git_bin is None:
        raise FileNotFoundError("git executable not found")
    try:
        return subprocess.run(  # noqa: S603 - fixed git executable with shell=False
            [git_bin, "-C", str(workspace_root), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            shell=False,
            timeout=timeout_sec,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise SpecialistRuntimeError(f"git command timed out after {timeout_sec}s") from exc


def _collect_files_walk(workspace_root: Path, max_depth: int) -> list[str]:
    found: list[str] = []
    for dirpath, dirnames, filenames in os.walk(workspace_root, followlinks=False):
        current = Path(dirpath)
        rel_dir = current.relative_to(workspace_root)
        depth = len(rel_dir.parts)
        kept_dirs: list[str] = []
        for dirname in sorted(dirnames):
            child = current / dirname
            rel_parts = (*rel_dir.parts, dirname)
            if child.is_symlink():
                continue
            if _is_ignored_relpath(rel_parts):
                continue
            if depth + 1 >= max_depth:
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
            found.append(Path(*rel_parts).as_posix())
    return sorted(found)


def _collect_files_git(
    workspace_root: Path, max_depth: int, timeout_sec: float
) -> list[str] | None:
    """List tracked and untracked non-ignored files via git; None if unavailable/non-git."""
    try:
        result = _run_git(
            workspace_root,
            ("ls-files", "-z", "--cached", "--others", "--exclude-standard"),
            timeout_sec,
        )
    except FileNotFoundError:
        return None
    if result.returncode != 0:
        return None
    seen: set[str] = set()
    found: list[str] = []
    for raw_rel in result.stdout.split("\0"):
        if not raw_rel:
            continue
        rel = Path(raw_rel)
        if rel.is_absolute() or ".." in rel.parts:
            continue
        rel_parts = rel.parts
        if len(rel_parts) > max_depth or _is_ignored_relpath(rel_parts):
            continue
        candidate = workspace_root / rel
        if not _is_within_workspace(candidate, workspace_root):
            continue
        posix = rel.as_posix()
        if posix not in seen:
            seen.add(posix)
            found.append(posix)
    return sorted(found)


def _filter_git_status(raw_output: str) -> list[str]:
    """Parse ``git status --short --branch -z`` and drop ignored/sensitive paths."""
    tokens = raw_output.split("\0")
    lines: list[str] = []
    index = 0
    while index < len(tokens):
        entry = tokens[index]
        index += 1
        if not entry:
            continue
        if entry.startswith("## "):
            lines.append(entry)
            continue
        if len(entry) < 4:
            continue
        status = entry[:2]
        path = entry[3:]
        orig_path: str | None = None
        if ("R" in status or "C" in status) and index < len(tokens):
            orig_path = tokens[index]
            index += 1
        if _is_ignored_relpath(Path(path).parts):
            continue
        if orig_path is not None and _is_ignored_relpath(Path(orig_path).parts):
            continue
        if orig_path is not None:
            lines.append(f"{status} {orig_path} -> {path}")
        else:
            lines.append(f"{status} {path}")
    return lines


def _collect_git_context(workspace_root: Path, timeout_sec: float) -> tuple[str | None, str | None]:
    """Return ``(git_context_text, note)`` without mutating the repository."""
    try:
        probe = _run_git(workspace_root, ("rev-parse", "--is-inside-work-tree"), timeout_sec)
    except FileNotFoundError:
        return None, "git unavailable; returned filesystem repo map only"
    if probe.returncode != 0 or probe.stdout.strip() != "true":
        return None, None

    sections: list[str] = []
    status = _run_git(workspace_root, ("status", "--short", "--branch", "-z"), timeout_sec)
    if status.returncode == 0 and status.stdout:
        lines = _filter_git_status(status.stdout)
        if lines:
            if len(lines) > _MAX_GIT_STATUS_LINES:
                extra = len(lines) - _MAX_GIT_STATUS_LINES
                lines = [*lines[:_MAX_GIT_STATUS_LINES], f"... (+{extra} more status lines)"]
            sections.append("git status:\n" + "\n".join(lines))

    log = _run_git(
        workspace_root,
        ("log", f"-n{_MAX_GIT_COMMITS}", "--oneline", "--no-decorate"),
        timeout_sec,
    )
    if log.returncode == 0 and log.stdout.strip():
        sections.append("recent commits:\n" + log.stdout.strip())

    diff_names = _run_git(workspace_root, ("diff", "--name-only"), timeout_sec)
    if diff_names.returncode == 0 and diff_names.stdout.strip():
        files = diff_names.stdout.strip().splitlines()
        safe_files = [f for f in files if not _is_ignored_relpath(Path(f).parts)]
        if safe_files:
            if len(safe_files) > _MAX_GIT_DIFF_FILES:
                extra = len(safe_files) - _MAX_GIT_DIFF_FILES
                safe_files = [*safe_files[:_MAX_GIT_DIFF_FILES], f"... (+{extra} more files)"]
            sections.append("changed files:\n" + "\n".join(safe_files))

    return ("\n\n".join(sections) if sections else None), None


def _format_repo_map(files: list[str], max_files: int) -> str:
    shown = files[:max_files]
    lines = list(shown)
    remaining = len(files) - len(shown)
    if remaining > 0:
        lines.append(f"... (+{remaining} more files)")
    return "\n".join(lines)


class RepoContextSpecialist:
    """Read-only enrich specialist producing a filtered repo map and optional Git summary."""

    name: str = SOURCE
    mode: SpecialistMode = "enrich"

    def __init__(self, settings: RepoContextSettings = DEFAULT_REPO_CONTEXT_SETTINGS) -> None:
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

        git_files: list[str] | None = None
        git_context: str | None = None
        git_note: str | None = None
        if self.settings.include_git:
            git_context, git_note = _collect_git_context(workspace_root, self.settings.timeout_sec)
            if git_context is not None or git_note is None:
                git_files = _collect_files_git(
                    workspace_root, self.settings.max_depth, self.settings.timeout_sec
                )

        files = (
            git_files
            if git_files is not None
            else _collect_files_walk(workspace_root, self.settings.max_depth)
        )

        items: list[ContextItem] = []
        if files:
            items.append(
                ContextItem(
                    kind="file_path",
                    source=SOURCE,
                    content=_format_repo_map(files, self.settings.max_files),
                )
            )
        if git_context is not None:
            items.append(ContextItem(kind="note", source=SOURCE, content=git_context))
        elif git_note is not None:
            items.append(ContextItem(kind="note", source=SOURCE, content=git_note))

        latency_ms = (time.perf_counter() - start) * 1000
        if not items:
            return SpecialistOutcome(
                specialist=self.name,
                mode=self.mode,
                accepted=False,
                reason="empty_workspace",
                model_version=MODEL_VERSION,
                latency_ms=latency_ms,
            )

        reason = "repo_and_git_context" if git_context is not None else "repo_map"
        return SpecialistOutcome(
            specialist=self.name,
            mode=self.mode,
            accepted=True,
            reason=reason,
            model_version=MODEL_VERSION,
            context=tuple(items),
            latency_ms=latency_ms,
        )
