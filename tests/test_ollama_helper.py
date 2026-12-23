"""Tests for the local loopback ollama_helper enrich specialist."""

import http.client
import json
import urllib.error
import urllib.request
from email.message import Message
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest

from windup_gate.config import ConfigError, load_config
from windup_gate.gate import Gate
from windup_gate.policy import Policy
from windup_gate.specialists.base import SpecialistInputError, SpecialistRuntimeError
from windup_gate.specialists.ollama_helper import (
    OllamaHelperSettings,
    OllamaHelperSpecialist,
)
from windup_gate.types import Prediction, Request


class _StubRouter:
    labels: tuple[str, ...] = ("summarize", "other")
    model_version = "stub-router"

    def predict(self, text: str) -> Prediction:
        return Prediction("summarize", 0.9, 0.5, "stub-router", {"summarize": 0.9})


class _FakeResponse:
    def __init__(self, body: bytes, status: int = 200):
        self._body = body
        self.status = status

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args: object) -> bool:
        return False


def _patch_opener(monkeypatch: pytest.MonkeyPatch, handler: Any) -> list[dict[str, Any]]:
    captured: list[dict[str, Any]] = []

    class _FakeOpener:
        def open(self, req: urllib.request.Request, timeout: float) -> _FakeResponse:
            payload = json.loads(req.data.decode("utf-8")) if isinstance(req.data, bytes) else {}
            captured.append(
                {
                    "url": req.full_url,
                    "method": req.get_method(),
                    "timeout": timeout,
                    "payload": payload,
                }
            )
            return handler(req, timeout)

    monkeypatch.setattr(urllib.request, "build_opener", lambda *args: _FakeOpener())
    return captured


def test_ollama_helper_returns_unverified_note_and_redacts_secrets(monkeypatch):
    def _ok_handler(req: urllib.request.Request, timeout: float) -> _FakeResponse:
        body = json.dumps({"message": {"content": "Short summary of request."}}).encode("utf-8")
        return _FakeResponse(body)

    captured = _patch_opener(monkeypatch, _ok_handler)
    settings = OllamaHelperSettings(
        model="bonsai-2:4b",
        url="http://localhost:11434/",
        timeout_seconds=7.5,
        max_input_chars=500,
        max_output_tokens=128,
        think=False,
    )
    specialist = OllamaHelperSpecialist(settings)
    request = Request(
        "Streść ten log",
        target_text="token=sk-1234567890abcdef1234 at /Users/alice/project/app.py",
    )

    outcome = specialist.run(request)

    assert outcome.accepted is True
    assert outcome.mode == "enrich"
    assert outcome.specialist == "ollama_helper"
    assert outcome.reason == "ollama_enriched"
    assert outcome.model_version == "ollama:bonsai-2:4b"
    assert outcome.latency_ms is not None and outcome.latency_ms >= 0
    assert len(outcome.context) == 1
    item = outcome.context[0]
    assert item.kind == "note"
    assert item.source == "ollama_helper"
    assert "bonsai-2:4b" in item.content
    assert "Short summary of request." in item.content

    assert len(captured) == 1
    call = captured[0]
    assert call["url"] == "http://localhost:11434/api/chat"
    assert call["method"] == "POST"
    assert call["timeout"] == 7.5
    sent_payload = call["payload"]
    assert sent_payload["model"] == "bonsai-2:4b"
    assert sent_payload["stream"] is False
    assert sent_payload["think"] is False
    assert sent_payload["options"] == {"num_predict": 128}
    user_content = sent_payload["messages"][1]["content"]
    assert "sk-1234567890abcdef1234" not in user_content
    assert "[REDACTED_SECRET]" in user_content
    assert "/Users/alice/project/app.py" not in user_content
    assert "[REDACTED_PATH]" in user_content


def test_ollama_helper_gate_integration_keeps_completed_false(monkeypatch):
    def _ok_handler(req: urllib.request.Request, timeout: float) -> _FakeResponse:
        body = json.dumps({"message": {"content": "Summary note"}}).encode("utf-8")
        return _FakeResponse(body)

    _patch_opener(monkeypatch, _ok_handler)
    gate = Gate(
        _StubRouter(),
        Policy(),
        specialists={"summarize": OllamaHelperSpecialist(OllamaHelperSettings())},
    )

    decision = gate.analyze(Request("Streść diff"))

    assert decision.route == "enrich"
    assert decision.completed is False
    assert decision.handler == "ollama_helper"
    assert decision.result is None
    assert len(decision.context) == 1


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "https://127.0.0.1:11434",
        "http://example.com:11434",
        "http://0.0.0.0:11434",
        "http://user:pass@127.0.0.1:11434",
        "http://127.0.0.1:11434/api/chat",
        "http://127.0.0.1:11434?x=1",
        "http://127.0.0.1:11434#frag",
        "http://127.0.0.1:99999",
    ],
)
def test_ollama_settings_rejects_non_loopback_or_malformed_url(bad_url: str):
    with pytest.raises(ValueError):
        OllamaHelperSettings(url=bad_url)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"model": "   "},
        {"timeout_seconds": 0},
        {"timeout_seconds": -1},
        {"timeout_seconds": float("nan")},
        {"timeout_seconds": 10**400},
        {"timeout_seconds": True},
        {"max_input_chars": 0},
        {"max_input_chars": True},
        {"max_output_tokens": 0},
        {"max_output_tokens": False},
        {"think": "no"},
    ],
)
def test_ollama_settings_validates_scalar_fields(kwargs: dict[str, Any]):
    with pytest.raises(ValueError):
        OllamaHelperSettings(**kwargs)


def test_ollama_helper_abstains_on_empty_input():
    specialist = OllamaHelperSpecialist()
    assert specialist.can_handle(Request("   ", target_text="  ")) == "empty_input"

    outcome = specialist.run(Request("   ", target_text=""))
    assert outcome.accepted is False
    assert outcome.reason == "empty_input"
    assert outcome.context == ()


def test_ollama_helper_rejects_oversized_input_without_truncation():
    specialist = OllamaHelperSpecialist(OllamaHelperSettings(max_input_chars=10))
    with pytest.raises(SpecialistInputError, match="max_input_chars"):
        specialist.run(Request("12345678901"))


def test_ollama_helper_maps_http_error_to_runtime_error(monkeypatch):
    def _http_error(req: urllib.request.Request, timeout: float) -> _FakeResponse:
        raise urllib.error.HTTPError(
            req.full_url, 503, "Service Unavailable", Message(), BytesIO(b"down")
        )

    _patch_opener(monkeypatch, _http_error)
    specialist = OllamaHelperSpecialist()
    with pytest.raises(SpecialistRuntimeError, match="HTTP 503"):
        specialist.run(Request("hello"))


def test_ollama_helper_maps_connection_and_timeout_to_runtime_error(monkeypatch):
    def _timeout(req: urllib.request.Request, timeout: float) -> _FakeResponse:
        raise TimeoutError("timed out")

    _patch_opener(monkeypatch, _timeout)
    with pytest.raises(SpecialistRuntimeError, match="timed out"):
        OllamaHelperSpecialist().run(Request("hello"))


@pytest.mark.parametrize(
    "exc",
    [
        http.client.BadStatusLine("NOT HTTP"),
        http.client.IncompleteRead(b"partial", 10),
    ],
)
def test_ollama_helper_maps_http_client_exceptions_to_runtime_error(
    monkeypatch: pytest.MonkeyPatch, exc: http.client.HTTPException
):
    def _broken_http(req: urllib.request.Request, timeout: float) -> _FakeResponse:
        raise exc

    _patch_opener(monkeypatch, _broken_http)
    with pytest.raises(SpecialistRuntimeError, match="Ollama request failed"):
        OllamaHelperSpecialist().run(Request("hello"))


@pytest.mark.parametrize(
    "raw_body,match",
    [
        (b"not-json", "invalid JSON"),
        (b"[]", "JSON object"),
        (b'{"done": true}', "message"),
        (b'{"message": {"content": "   "}}', "message.content"),
    ],
)
def test_ollama_helper_rejects_invalid_response_body(
    monkeypatch: pytest.MonkeyPatch, raw_body: bytes, match: str
):
    _patch_opener(monkeypatch, lambda req, timeout: _FakeResponse(raw_body))
    with pytest.raises(SpecialistRuntimeError, match=match):
        OllamaHelperSpecialist().run(Request("hello"))


def test_config_loads_ollama_helper_and_rejects_unknown_key(tmp_path: Path):
    cfg_path = tmp_path / "gate.toml"
    cfg_path.write_text(
        """
[router]
kind = "rules"

[specialists.summarize]
enabled = true
kind = "ollama_helper"
model = "bonsai-2:4b"
url = "http://127.0.0.1:11434"
timeout_seconds = 10.0
max_input_chars = 4000
max_output_tokens = 200
think = false
""",
        encoding="utf-8",
    )
    config = load_config(cfg_path)
    built = config.build_specialists()
    assert "summarize" in built
    assert isinstance(built["summarize"], OllamaHelperSpecialist)
    assert config.specialists[0].settings.check_files()[0][0] is True

    bad_cfg = tmp_path / "bad.toml"
    bad_cfg.write_text(
        """
[router]
kind = "rules"

[specialists.summarize]
kind = "ollama_helper"
url = "http://evil.example:11434"
""",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match=r"127\.0\.0\.1 or localhost"):
        load_config(bad_cfg)

    overflow_cfg = tmp_path / "overflow.toml"
    overflow_cfg.write_text(
        f"""
[router]
kind = "rules"

[specialists.summarize]
kind = "ollama_helper"
timeout_seconds = {10**400}
""",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="timeout_seconds"):
        load_config(overflow_cfg)


def test_gate_toml_example_parses_with_disabled_ollama_helper():
    config = load_config(Path("gate.toml.example"))
    ollama_specs = [spec for spec in config.specialists if spec.kind == "ollama_helper"]
    assert len(ollama_specs) == 1
    assert ollama_specs[0].enabled is False
