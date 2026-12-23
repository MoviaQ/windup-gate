"""Enrich specialist that calls a local loopback Ollama server for short helper notes."""

import http.client
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

from windup_gate.specialists.base import SpecialistInputError, SpecialistRuntimeError
from windup_gate.telemetry import redact_text
from windup_gate.types import ContextItem, Request, SpecialistMode, SpecialistOutcome

DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_OLLAMA_MODEL = "bonsai-2:4b"
DEFAULT_TIMEOUT_SECONDS = 15.0
DEFAULT_MAX_INPUT_CHARS = 8000
DEFAULT_MAX_OUTPUT_TOKENS = 256
_ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost"})
_SYSTEM_PROMPT = (
    "You are a concise local helper preparing an unverified context note for another LLM. "
    "Summarize the input accurately, preserve exact file paths, symbols, line numbers, and error "
    "names, and do not invent missing details."
)


def _validate_loopback_url(raw_url: str) -> str:
    if not isinstance(raw_url, str) or not raw_url.strip():
        raise ValueError("url must be a nonempty string")
    parsed = urllib.parse.urlparse(raw_url.strip())
    if parsed.scheme != "http":
        raise ValueError(f"Ollama URL must use http:// loopback, got {raw_url!r}")
    if parsed.hostname not in _ALLOWED_HOSTS:
        raise ValueError(f"Ollama URL host must be 127.0.0.1 or localhost, got {parsed.hostname!r}")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Ollama URL must not include credentials")
    if parsed.path not in {"", "/"} or parsed.params or parsed.query or parsed.fragment:
        raise ValueError("Ollama URL must be a bare origin without path, query, or fragment")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError(f"Ollama URL has invalid port: {exc}") from exc
    if port is not None:
        return f"http://{parsed.hostname}:{port}"
    return f"http://{parsed.hostname}"


@dataclass(frozen=True)
class OllamaHelperSettings:
    """Validated settings for the local Ollama enrich specialist."""

    model: str = DEFAULT_OLLAMA_MODEL
    url: str = DEFAULT_OLLAMA_URL
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    max_input_chars: int = DEFAULT_MAX_INPUT_CHARS
    max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS
    think: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.model, str) or not self.model.strip():
            raise ValueError("model must be a nonempty string")
        normalized_model = self.model.strip()
        normalized_url = _validate_loopback_url(self.url)
        if isinstance(self.timeout_seconds, bool) or not isinstance(
            self.timeout_seconds, (int, float)
        ):
            raise ValueError("timeout_seconds must be a finite positive number")
        try:
            timeout = float(self.timeout_seconds)
        except OverflowError as exc:
            raise ValueError("timeout_seconds must be a finite positive number") from exc
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout_seconds must be a finite positive number")
        if (
            isinstance(self.max_input_chars, bool)
            or not isinstance(self.max_input_chars, int)
            or self.max_input_chars <= 0
        ):
            raise ValueError("max_input_chars must be a positive integer")
        if (
            isinstance(self.max_output_tokens, bool)
            or not isinstance(self.max_output_tokens, int)
            or self.max_output_tokens <= 0
        ):
            raise ValueError("max_output_tokens must be a positive integer")
        if not isinstance(self.think, bool):
            raise ValueError("think must be a boolean")
        object.__setattr__(self, "model", normalized_model)
        object.__setattr__(self, "url", normalized_url)
        object.__setattr__(self, "timeout_seconds", timeout)

    def check_files(self) -> tuple[tuple[bool, str], ...]:
        """Validate configuration statically without contacting the Ollama server."""
        return ((True, f"Ollama endpoint configured: {self.url} ({self.model})"),)


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> urllib.request.Request | None:
        raise SpecialistRuntimeError(f"Ollama returned unexpected redirect HTTP {code}")


def _build_input_text(request: Request) -> str:
    text = request.text.strip()
    target = (request.target_text or "").strip()
    if text and target:
        return f"{text}\n\n{target}"
    return text or target


def _call_ollama_chat(settings: OllamaHelperSettings, redacted_input: str) -> str:
    endpoint = f"{settings.url}/api/chat"
    payload = {
        "model": settings.model,
        "stream": False,
        "think": settings.think,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": redacted_input},
        ],
        "options": {"num_predict": settings.max_output_tokens},
    }
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(  # noqa: S310
        endpoint,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirectHandler())
    try:
        with opener.open(req, timeout=settings.timeout_seconds) as response:
            status = getattr(response, "status", 200)
            if status != 200:
                raise SpecialistRuntimeError(f"Ollama returned HTTP {status}")
            raw_bytes = response.read()
    except SpecialistRuntimeError:
        raise
    except urllib.error.HTTPError as exc:
        raise SpecialistRuntimeError(f"Ollama returned HTTP {exc.code}: {exc.reason}") from exc
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as exc:
        raise SpecialistRuntimeError(f"Ollama request failed: {exc}") from exc

    try:
        parsed = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SpecialistRuntimeError(f"Ollama returned invalid JSON: {exc}") from exc

    if not isinstance(parsed, dict):
        raise SpecialistRuntimeError("Ollama response must be a JSON object")
    message = parsed.get("message")
    if not isinstance(message, dict):
        raise SpecialistRuntimeError("Ollama response missing 'message' object")
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise SpecialistRuntimeError("Ollama response missing nonempty 'message.content'")
    return content.strip()


class OllamaHelperSpecialist:
    """Enrich specialist delegating short summarization/helper tasks to local Ollama."""

    name: str = "ollama_helper"
    mode: SpecialistMode = "enrich"

    def __init__(self, settings: OllamaHelperSettings | None = None):
        self.settings = settings or OllamaHelperSettings()

    def can_handle(self, request: Request) -> str | None:
        if not _build_input_text(request):
            return "empty_input"
        return None

    def run(self, request: Request) -> SpecialistOutcome:
        start = time.perf_counter()
        raw_input = _build_input_text(request)
        if not raw_input:
            latency_ms = (time.perf_counter() - start) * 1000
            return SpecialistOutcome(
                specialist=self.name,
                mode=self.mode,
                accepted=False,
                reason="empty_input",
                model_version=f"ollama:{self.settings.model}",
                latency_ms=latency_ms,
            )
        if len(raw_input) > self.settings.max_input_chars:
            raise SpecialistInputError(
                f"Input length {len(raw_input)} exceeds max_input_chars "
                f"({self.settings.max_input_chars})"
            )
        redacted_input = redact_text(raw_input, redact_secrets=True, redact_paths=True)
        reply = _call_ollama_chat(self.settings, redacted_input)
        latency_ms = (time.perf_counter() - start) * 1000
        item = ContextItem(
            kind="note",
            source=self.name,
            content=f"[ollama_helper:{self.settings.model} — unverified helper note]\n{reply}",
        )
        return SpecialistOutcome(
            specialist=self.name,
            mode=self.mode,
            accepted=True,
            reason="ollama_enriched",
            model_version=f"ollama:{self.settings.model}",
            context=(item,),
            latency_ms=latency_ms,
        )
