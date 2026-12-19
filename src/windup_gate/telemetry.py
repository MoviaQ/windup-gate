"""Opt-in local JSONL telemetry with secret/path redaction and sample export."""

import hashlib
import json
import os
import re
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from windup_gate.text import normalized_text
from windup_gate.types import Decision, Request

DEFAULT_LOG_PATH = Path("data/private/logs.jsonl")
DEFAULT_EXPORT_PATH = Path("data/private/samples-to-label.jsonl")
DEFAULT_SOURCE = "user-real-v1"
_FORBIDDEN_EXPORT_DIRS = (
    Path("data/demo"),
    Path("data/curated"),
    Path("reports"),
)

_PRIVATE_KEY_BLOCK_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
    re.DOTALL,
)
_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    _PRIVATE_KEY_BLOCK_RE,
    re.compile(r"\b(?:sk|pk)-[A-Za-z0-9_-]{12,}\b"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{16,}\b"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(
        r"(?i)\b(api[_-]?key|token|secret|password|passwd)\s*([=:])\s*['\"]?[^\s'\",;]{4,}['\"]?"
    ),
)
_PATH_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"/(?:Users|home)/[^\s'\"<>|,;)]+"),
    re.compile(r"(?<!\S)~/[^\s'\"<>|,;)]+"),
    re.compile(r"\b[A-Za-z]:\\Users\\[^\s'\"<>|,;)]+"),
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
        for pattern in _SECRET_PATTERNS:
            if pattern.groups == 2:
                result = pattern.sub(r"\1\2[REDACTED_SECRET]", result)
            else:
                result = pattern.sub("[REDACTED_SECRET]", result)
    if redact_paths:
        for pattern in _PATH_PATTERNS:
            result = pattern.sub("[REDACTED_PATH]", result)
    return result


def _ensure_private_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        os.chmod(path.parent, 0o700)


def _ensure_not_public_path(output_path: Path) -> None:
    resolved = output_path.resolve()
    cwd = Path.cwd().resolve()
    for forbidden in _FORBIDDEN_EXPORT_DIRS:
        forbidden_resolved = (cwd / forbidden).resolve()
        if resolved == forbidden_resolved or resolved.is_relative_to(forbidden_resolved):
            raise ValueError(
                f"Refusing to export private logs into public directory "
                f"'{forbidden}': {output_path}"
            )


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
        text: str | None
        if not self.store_text:
            text = None
        else:
            text = redact_text(
                request.text,
                redact_secrets=self.redact_secrets,
                redact_paths=self.redact_paths,
            )
        error: str | None = None
        if decision.error is not None:
            error = redact_text(
                decision.error,
                redact_secrets=self.redact_secrets,
                redact_paths=self.redact_paths,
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
        entry = self.build_entry(request, decision, latency_ms=latency_ms)
        line = json.dumps(entry, ensure_ascii=False, allow_nan=False) + "\n"
        with self._lock:
            _ensure_private_parent(self.log_path)
            flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
            fd = os.open(self.log_path, flags, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as handle:
                handle.write(line)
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

        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]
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

    _ensure_private_parent(output_path)
    payload = "".join(
        json.dumps(sample, ensure_ascii=False, allow_nan=False) + "\n" for sample in samples
    )
    output_path.write_text(payload, encoding="utf-8")
    if os.name == "posix":
        os.chmod(output_path, 0o600)

    return {
        "input": str(log_path),
        "output": str(output_path),
        "source": source,
        "exported": len(samples),
        "skipped_empty": skipped_empty,
        "skipped_duplicates": skipped_duplicates,
    }
