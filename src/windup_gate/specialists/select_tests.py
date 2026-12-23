"""Read-only enrich specialist mapping changed files to related test files.

Changed paths come from ``request.extra["changed_files"]`` or from ``git diff`` in
``request.workspace``. Matching uses test file naming conventions and a simple
import scan; tests are never executed and the repository is never mutated.
"""

import math
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from windup_gate.specialists.base import SpecialistInputError, SpecialistRuntimeError
from windup_gate.specialists.workspace import is_ignored_relpath, is_within_workspace
from windup_gate.types import ContextItem, Request, SpecialistMode, SpecialistOutcome

SOURCE = "select_tests"
MODEL_VERSION = "select-tests-v1"
DEFAULT_MAX_RESULTS = 10
DEFAULT_TIMEOUT_SEC = 2.0
DEFAULT_MAX_FILE_SIZE_BYTES = 200_000
NAME_MATCH_SCORE = 2.0
IMPORT_MATCH_SCORE = 1.0
_SOURCE_ROOTS = frozenset({"src", "lib"})
_TEST_NAME_PATTERN = re.compile(r"^(?:test_.+|.+_test)\.py$")


def _require_positive_int(name: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")


def _require_positive_float(name: str, value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite positive number")
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be a finite positive number") from exc
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{name} must be a finite positive number")
    return number


@dataclass(frozen=True)
class SelectTestsSettings:
    """Validated limits for ``SelectTestsSpecialist``."""

    max_results: int = DEFAULT_MAX_RESULTS
    timeout_sec: float = DEFAULT_TIMEOUT_SEC
    max_file_size_bytes: int = DEFAULT_MAX_FILE_SIZE_BYTES

    def __post_init__(self) -> None:
        _require_positive_int("max_results", self.max_results)
        _require_positive_int("max_file_size_bytes", self.max_file_size_bytes)
        object.__setattr__(
            self, "timeout_sec", _require_positive_float("timeout_sec", self.timeout_sec)
        )

    def check_files(self) -> tuple[tuple[bool, str], ...]:
        """No external files are required for select_tests."""
        return ()


DEFAULT_SELECT_TESTS_SETTINGS = SelectTestsSettings()


def _run_git(
    workspace_root: Path, args: tuple[str, ...], timeout_sec: float
) -> subprocess.CompletedProcess[str]:
    git_bin = shutil.which("git")
    if git_bin is None:
        raise SpecialistRuntimeError("git executable not found")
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
    except OSError as exc:
        raise SpecialistRuntimeError(f"git command failed: {exc}") from exc


def _parse_relative_parts(raw: object) -> tuple[str, ...] | None:
    if not isinstance(raw, str) or not raw.strip() or "\0" in raw:
        return None
    path = Path(raw)
    if path.is_absolute():
        return None
    parts = tuple(part for part in path.parts if part not in ("", "."))
    if not parts or ".." in parts:
        return None
    return parts


def _parse_extra_changed_files(raw: object) -> list[tuple[str, tuple[str, ...]]]:
    if not isinstance(raw, (list, tuple)):
        raise SpecialistInputError("changed_files must be a list of workspace-relative paths")
    changed: list[tuple[str, tuple[str, ...]]] = []
    seen: set[str] = set()
    for item in raw:
        parts = _parse_relative_parts(item)
        if parts is None:
            raise SpecialistInputError(
                "changed_files entries must be workspace-relative paths without parent traversal"
            )
        if is_ignored_relpath(parts):
            continue
        rel = Path(*parts).as_posix()
        if rel in seen:
            continue
        seen.add(rel)
        changed.append((rel, parts))
    changed.sort(key=lambda item: item[0])
    return changed


def _collect_changed_from_git(
    workspace_root: Path, timeout_sec: float
) -> list[tuple[str, tuple[str, ...]]] | str:
    probe = _run_git(workspace_root, ("rev-parse", "--is-inside-work-tree"), timeout_sec)
    if probe.returncode != 0:
        if "not a git repository" in probe.stderr.lower():
            return "not_a_git_repository"
        detail = probe.stderr.strip() or f"exit code {probe.returncode}"
        raise SpecialistRuntimeError(f"git rev-parse failed: {detail}")
    if probe.stdout.strip() != "true":
        return "not_a_git_repository"

    changed: list[tuple[str, tuple[str, ...]]] = []
    seen: set[str] = set()
    for args in (
        ("diff", "--name-only", "-z", "--relative"),
        ("diff", "--cached", "--name-only", "-z", "--relative"),
    ):
        result = _run_git(workspace_root, args, timeout_sec)
        if result.returncode != 0:
            detail = result.stderr.strip() or f"exit code {result.returncode}"
            raise SpecialistRuntimeError(f"git diff failed: {detail}")
        for raw in result.stdout.split("\0"):
            if not raw:
                continue
            parts = _parse_relative_parts(raw)
            if parts is None or is_ignored_relpath(parts):
                continue
            rel = Path(*parts).as_posix()
            if rel in seen:
                continue
            seen.add(rel)
            changed.append((rel, parts))
    changed.sort(key=lambda item: item[0])
    return changed


def _is_test_filename(name: str) -> bool:
    return _TEST_NAME_PATTERN.match(name) is not None


def _source_stem(parts: tuple[str, ...]) -> str | None:
    name = parts[-1]
    if not name.endswith(".py"):
        return None
    stem = name[: -len(".py")]
    if stem == "__init__":
        if len(parts) < 2:
            return None
        return parts[-2]
    return stem


def _source_module_names(parts: tuple[str, ...]) -> tuple[str, ...]:
    if not parts[-1].endswith(".py"):
        return ()
    candidates: list[str] = []
    raw_parts = list(parts)
    stripped_parts = list(parts)
    if len(stripped_parts) > 1 and stripped_parts[0] in _SOURCE_ROOTS:
        stripped_parts = stripped_parts[1:]
    for module_parts in (raw_parts, stripped_parts):
        stem = module_parts[-1][: -len(".py")]
        name_parts = module_parts[:-1] if stem == "__init__" else [*module_parts[:-1], stem]
        if not name_parts:
            continue
        module = ".".join(name_parts)
        if module not in candidates:
            candidates.append(module)
    return tuple(candidates)


def _module_import_patterns(module: str) -> tuple[re.Pattern[str], ...]:
    escaped = re.escape(module)
    patterns = [
        re.compile(rf"^\s*from\s+{escaped}(?:\.\w+)*\s+import\b", re.MULTILINE),
        re.compile(
            rf"^\s*import\s+(?:[\w.]+(?:\s+as\s+\w+)?\s*,\s*)*"
            rf"{escaped}(?:\.\w+)*(?:\s+as\s+\w+)?"
            rf"(?:\s*,\s*[\w.]+(?:\s+as\s+\w+)?)*\s*(?:#.*)?$",
            re.MULTILINE,
        ),
    ]
    if "." in module:
        parent, leaf = module.rsplit(".", 1)
        patterns.append(
            re.compile(
                rf"^\s*from\s+{re.escape(parent)}\s+import\s+"
                rf"(?:\([^)]*\b{re.escape(leaf)}\b[^)]*\)|[^\n]*\b{re.escape(leaf)}\b)",
                re.MULTILINE,
            )
        )
    return tuple(patterns)


def _collect_test_files(workspace_root: Path) -> list[str]:
    found: list[str] = []
    for dirpath, dirnames, filenames in os.walk(workspace_root, followlinks=False):
        current = Path(dirpath)
        rel_dir = current.relative_to(workspace_root)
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
            if not _is_test_filename(filename):
                continue
            rel_parts = (*rel_dir.parts, filename)
            if is_ignored_relpath(rel_parts):
                continue
            file_path = current / filename
            if not is_within_workspace(file_path, workspace_root):
                continue
            if not file_path.is_file():
                continue
            found.append(Path(*rel_parts).as_posix())
    return sorted(found)


def _read_bounded_text(
    file_path: Path, workspace_root: Path, max_file_size_bytes: int
) -> str | None:
    try:
        if not is_within_workspace(file_path, workspace_root):
            return None
        if file_path.stat().st_size > max_file_size_bytes:
            return None
        return file_path.read_text(encoding="utf-8", errors="replace")
    except (OSError, UnicodeError):
        return None


def _abstain(specialist: str, mode: SpecialistMode, reason: str, start: float) -> SpecialistOutcome:
    return SpecialistOutcome(
        specialist=specialist,
        mode=mode,
        accepted=False,
        reason=reason,
        model_version=MODEL_VERSION,
        latency_ms=(time.perf_counter() - start) * 1000,
    )


class SelectTestsSpecialist:
    """Read-only enrich specialist that selects tests related to changed files."""

    name: str = SOURCE
    mode: SpecialistMode = "enrich"

    def __init__(self, settings: SelectTestsSettings = DEFAULT_SELECT_TESTS_SETTINGS) -> None:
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

        if "changed_files" in request.extra:
            changed = _parse_extra_changed_files(request.extra["changed_files"])
        else:
            collected = _collect_changed_from_git(workspace_root, self.settings.timeout_sec)
            if isinstance(collected, str):
                return _abstain(self.name, self.mode, collected, start)
            changed = collected
        if not changed:
            return _abstain(self.name, self.mode, "no_changed_files", start)

        test_files = _collect_test_files(workspace_root)
        test_file_set = set(test_files)
        scores: dict[str, float] = {}
        reasons: dict[str, list[str]] = {}
        content_cache: dict[str, str | None] = {}

        def add_match(test_rel: str, score: float, reason: str) -> None:
            scores[test_rel] = scores.get(test_rel, 0.0) + score
            reasons.setdefault(test_rel, []).append(reason)

        def read_test(test_rel: str) -> str | None:
            if test_rel not in content_cache:
                content_cache[test_rel] = _read_bounded_text(
                    workspace_root / test_rel,
                    workspace_root,
                    self.settings.max_file_size_bytes,
                )
            return content_cache[test_rel]

        for changed_rel, changed_parts in changed:
            if _is_test_filename(changed_parts[-1]) and changed_rel in test_file_set:
                add_match(changed_rel, NAME_MATCH_SCORE, f"changed test file {changed_rel}")

            stem = _source_stem(changed_parts)
            if stem is None:
                continue
            name_candidates = {f"test_{stem}.py", f"{stem}_test.py"}
            import_checks = [
                (module, _module_import_patterns(module))
                for module in _source_module_names(changed_parts)
            ]
            for test_rel in test_files:
                if Path(test_rel).name in name_candidates:
                    add_match(test_rel, NAME_MATCH_SCORE, f"test name matches {changed_rel}")
                if not import_checks:
                    continue
                content = read_test(test_rel)
                if not content:
                    continue
                for module, patterns in import_checks:
                    if any(pattern.search(content) for pattern in patterns):
                        add_match(
                            test_rel,
                            IMPORT_MATCH_SCORE,
                            f"imports {module} for {changed_rel}",
                        )
                        break

        if not scores:
            return _abstain(self.name, self.mode, "no_related_tests", start)

        ordered = sorted(scores, key=lambda rel: (-scores[rel], rel))[: self.settings.max_results]
        items = tuple(
            ContextItem(
                kind="file_path",
                source=SOURCE,
                path=rel,
                content="; ".join(reasons[rel]),
                score=scores[rel],
            )
            for rel in ordered
        )
        return SpecialistOutcome(
            specialist=self.name,
            mode=self.mode,
            accepted=True,
            reason="related_tests_found",
            model_version=MODEL_VERSION,
            context=items,
            latency_ms=(time.perf_counter() - start) * 1000,
        )
