"""Opt-in local JSONL telemetry with secret/path redaction and sample export."""

import hashlib
import json
import os
import re
import tempfile
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from windup_gate.text import normalized_text
from windup_gate.types import Decision, Request

DEFAULT_LOG_PATH = Path("data/private/logs.jsonl")
DEFAULT_EXPORT_PATH = Path("data/private/samples-to-label.jsonl")
DEFAULT_SOURCE = "user-real-v1"
_REPO_ROOT = Path(__file__).resolve().parents[2]
_FORBIDDEN_EXPORT_DIRS = (
    Path("data/demo"),
    Path("data/curated"),
    Path("reports"),
)

_SECRET_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
            re.DOTALL,
        ),
        "[REDACTED_SECRET]",
    ),
    (
        re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*", re.DOTALL),
        "[REDACTED_SECRET]",
    ),
    (
        re.compile(r"\b(?:sk|pk)(?:-[A-Za-z0-9_-]{12,}|_(?:live|test)_[A-Za-z0-9]{12,})"),
        "[REDACTED_SECRET]",
    ),
    (
        re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}\b"),
        "[REDACTED_SECRET]",
    ),
    (
        re.compile(r"\bgithub_pat_[A-Za-z0-9_]{16,}\b"),
        "[REDACTED_SECRET]",
    ),
    (
        re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
        "[REDACTED_SECRET]",
    ),
    (
        re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^/\s:@]*):([^/\s@]+)@"),
        r"\1:[REDACTED_SECRET]@",
    ),
    (
        re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{8,}"),
        "Bearer [REDACTED_SECRET]",
    ),
    (
        re.compile(
            r"(?i)\b([A-Za-z0-9_-]*(?:api[_-]?key|token|secret|password|passwd))"
            r"(\s*[=:]\s*)['\"]?[^\s'\",;]{4,}['\"]?"
        ),
        r"\1\2[REDACTED_SECRET]",
    ),
)
_PATH_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"(?:file://|(?<![A-Za-z0-9_.:/-]))/(?:Users|home)/[^\s'\"<>|,;)]+"),
        "[REDACTED_PATH]",
    ),
    (
        re.compile(r"(?<!\S)~/[^\s'\"<>|,;)]+"),
        "[REDACTED_PATH]",
    ),
    (
        re.compile(r"\b[A-Za-z]:[\\/]Users[\\/][^\s'\"<>|,;)]+"),
        "[REDACTED_PATH]",
    ),
)


def redact_text(
    text: str,
    *,
    redact_secrets: bool = True,
    redact_paths: bool = True,
) -> str:
    """Mask common secret patterns and user-specific file paths in a log copy."""
    result = text
    if redact_secrets:
        for pattern, replacement in _SECRET_RULES:
            result = pattern.sub(replacement, result)
    if redact_paths:
        for pattern, replacement in _PATH_RULES:
            result = pattern.sub(replacement, result)
    return result


def _ensure_private_parent(path: Path) -> None:
    """Create missing parent directories with mode 0700 without modifying existing dirs."""
    missing: list[Path] = []
    current = path.parent
    while not current.exists():
        missing.append(current)
        parent = current.parent
        if parent == current:
            break
        current = parent
    for directory in reversed(missing):
        directory.mkdir(mode=0o700, exist_ok=True)
        if os.name == "posix":
            os.chmod(directory, 0o700)


def _ensure_not_public_path(path: Path) -> None:
    resolved = path.resolve()
    roots = {_REPO_ROOT, Path.cwd().resolve()}
    for root in roots:
        for forbidden in _FORBIDDEN_EXPORT_DIRS:
            forbidden_resolved = (root / forbidden).resolve()
            if resolved == forbidden_resolved or resolved.is_relative_to(forbidden_resolved):
                raise ValueError(
                    f"Refusing to write private telemetry into public directory "
                    f"'{forbidden}': {path}"
                )


def _encode_jsonl_line(entry: dict[str, Any]) -> bytes:
    line = json.dumps(entry, ensure_ascii=False, allow_nan=False) + "\n"
    try:
        return line.encode("utf-8")
    except UnicodeEncodeError:
        return (json.dumps(entry, ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def _append_private_bytes(path: Path, data: bytes) -> None:
    _ensure_private_parent(path)
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
    fd = os.open(path, flags, 0o600)
    if os.name == "posix":
        os.fchmod(fd, 0o600)
    with os.fdopen(fd, "ab") as handle:
        handle.write(data)


def _write_private_atomic(path: Path, data: bytes) -> None:
    _ensure_private_parent(path)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        if os.name == "posix":
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp_path, path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


class TelemetryLogger:
    """Thread-safe local JSONL logger for Gate routing decisions."""

    def __init__(
        self,
        log_path: Path = DEFAULT_LOG_PATH,
        *,
        store_text: bool = True,
        redact_secrets: bool = True,
        redact_paths: bool = True,
    ) -> None:
        self.log_path = Path(log_path)
        _ensure_not_public_path(self.log_path)
        self.store_text = store_text
        self.redact_secrets = redact_secrets
        self.redact_paths = redact_paths
        self._lock = threading.Lock()

    def build_entry(
        self,
        request: Request,
        decision: Decision,
        *,
        latency_ms: float | None = None,
    ) -> dict[str, Any]:
        text = (
            redact_text(
                request.text,
                redact_secrets=self.redact_secrets,
                redact_paths=self.redact_paths,
            )
            if self.store_text
            else None
        )
        error = (
            redact_text(
                decision.error,
                redact_secrets=self.redact_secrets,
                redact_paths=self.redact_paths,
            )
            if decision.error is not None
            else None
        )
        prediction_payload: dict[str, Any] | None = None
        if decision.prediction is not None:
            pred = decision.prediction
            prediction_payload = {
                "label": pred.label,
                "score": pred.score,
                "margin": pred.margin,
                "model_version": pred.model_version,
                "score_kind": pred.score_kind,
            }
        return {
            "timestamp": datetime.now(UTC).isoformat(),
            "prompt_length": len(request.text),
            "text": text,
            "route": decision.route,
            "reason": decision.reason,
            "handler": decision.handler,
            "completed": decision.completed,
            "prediction": prediction_payload,
            "specialist_latency_ms": latency_ms,
            "error": error,
        }

    def record(
        self,
        request: Request,
        decision: Decision,
        *,
        latency_ms: float | None = None,
    ) -> dict[str, Any]:
        _ensure_not_public_path(self.log_path)
        entry = self.build_entry(request, decision, latency_ms=latency_ms)
        data = _encode_jsonl_line(entry)
        with self._lock:
            _append_private_bytes(self.log_path, data)
        return entry


def export_samples(
    log_path: Path,
    output_path: Path,
    *,
    source: str = DEFAULT_SOURCE,
    default_label: str = "",
    limit: int | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Export unique logged prompts to a JSONL file ready for manual labeling."""
    if not source.strip():
        raise ValueError("source must be a nonempty string")
    if limit is not None and limit < 1:
        raise ValueError("limit must be at least 1")

    log_path = Path(log_path)
    output_path = Path(output_path)
    _ensure_not_public_path(output_path)
    if output_path.exists() and not force:
        raise FileExistsError(
            f"Refusing to overwrite existing file '{output_path}' without force=True"
        )

    lines = log_path.read_text(encoding="utf-8").splitlines()
    seen_texts: set[str] = set()
    samples: list[dict[str, Any]] = []
    skipped_empty = 0
    skipped_duplicates = 0

    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in telemetry log at {log_path}:{number}") from exc
        if not isinstance(record, dict):
            raise ValueError(f"Expected JSON object in telemetry log at {log_path}:{number}")
        raw_text = record.get("text")
        if not isinstance(raw_text, str) or not raw_text.strip():
            skipped_empty += 1
            continue
        key = normalized_text(raw_text)
        if key in seen_texts:
            skipped_duplicates += 1
            continue
        seen_texts.add(key)

        digest = hashlib.sha256(key.encode("utf-8", errors="surrogatepass")).hexdigest()[:12]
        prediction = record.get("prediction")
        suggested_label = (
            prediction.get("label")
            if isinstance(prediction, dict) and isinstance(prediction.get("label"), str)
            else None
        )
        samples.append(
            {
                "id": f"real-{digest}",
                "text": raw_text,
                "label": default_label,
                "group_id": f"real-{digest}",
                "source": source,
                "suggested_label": suggested_label,
                "route": record.get("route"),
                "timestamp": record.get("timestamp"),
            }
        )
        if limit is not None and len(samples) >= limit:
            break

    payload = b"".join(_encode_jsonl_line(sample) for sample in samples)
    _write_private_atomic(output_path, payload)

    return {
        "input": str(log_path),
        "output": str(output_path),
        "source": source,
        "exported": len(samples),
        "skipped_empty": skipped_empty,
        "skipped_duplicates": skipped_duplicates,
    }
