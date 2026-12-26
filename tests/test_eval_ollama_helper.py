"""Tests for the WG-051 A/B benchmark script benchmarks/eval_ollama_helper.py."""

import http.client
import importlib.util
import json
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from windup_gate.specialists.ollama_helper import OllamaHelperSettings, OllamaHelperSpecialist
from windup_gate.types import Request

ROOT = Path(__file__).resolve().parents[1]


def _load_module(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.syspath_prepend(str(ROOT / "benchmarks"))
    path = ROOT / "benchmarks" / "eval_ollama_helper.py"
    spec = importlib.util.spec_from_file_location("benchmark_eval_ollama_helper", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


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


def _chat_response(content: str, prompt_tokens: int = 1000, summary_tokens: int = 250) -> bytes:
    return json.dumps(
        {
            "message": {"content": content},
            "prompt_eval_count": prompt_tokens,
            "eval_count": summary_tokens,
            "prompt_eval_duration": 1_000_000,
            "eval_duration": 2_000_000,
            "total_duration": 3_000_000,
            "done_reason": "stop",
        }
    ).encode("utf-8")


def _settings(**overrides: Any) -> OllamaHelperSettings:
    defaults: dict[str, Any] = {
        "model": "bonsai-2:4b",
        "url": "http://127.0.0.1:11434",
        "timeout_seconds": 30.0,
        "max_input_chars": 100_000,
        "max_output_tokens": 256,
        "think": False,
    }
    defaults.update(overrides)
    return OllamaHelperSettings(**defaults)


def test_extract_key_facts_finds_error_names_and_path_lines(monkeypatch):
    module = _load_module(monkeypatch)
    text = (
        "Traceback (most recent call last):\n"
        '  File "src/app.py", line 42, in main\n'
        "ValueError: something broke\n"
        "See src/other.py:17 for details and TypeError here."
    )
    facts = module.extract_key_facts(text)
    assert "ValueError" in facts
    assert "TypeError" in facts
    assert "src/app.py:42" in facts
    assert "src/other.py:17" in facts
    assert len(facts) == len(set(facts))


def test_measure_case_computes_reduction_and_fact_preservation(monkeypatch):
    module = _load_module(monkeypatch)
    summary = "ValueError in src/app.py:42 was summarized."
    _patch_opener(monkeypatch, lambda req, timeout: _FakeResponse(_chat_response(summary)))
    case = module.Case(
        "case_1",
        "test case",
        'Traceback: File "src/app.py", line 42, in main\nValueError: boom\nKeyError: lost',
    )
    result = module.measure_case(case, url="http://127.0.0.1:11434", settings=_settings())
    assert result["status"] == "measured"
    assert result["A"]["input_tokens_proxy"] == 1000
    assert result["B"]["eval_count"] == 250
    assert result["token_reduction_ratio"] == 0.75
    facts = result["facts"]
    assert facts["preserved"] == 2  # ValueError, src/app.py:42
    assert facts["lost_by_model"] == 1  # KeyError
    assert facts["missing"] == ["KeyError"]
    assert result["B"]["done_reason"] == "stop"


def test_measure_case_payload_matches_specialist_payload(monkeypatch):
    module = _load_module(monkeypatch)
    text = 'File "src/app.py", line 42, in main\nValueError: boom'
    captured_benchmark: list[dict[str, Any]] = []

    def _handler(req: urllib.request.Request, timeout: float) -> _FakeResponse:
        return _FakeResponse(_chat_response("summary"))

    captured_benchmark = _patch_opener(monkeypatch, _handler)
    case = module.Case("case_1", "test case", text)
    settings = _settings()
    module.measure_case(case, url="http://127.0.0.1:11434", settings=settings)
    benchmark_payload = captured_benchmark[0]["payload"]

    captured_specialist = _patch_opener(monkeypatch, _handler)
    OllamaHelperSpecialist(settings).run(Request(text=text))
    specialist_payload = captured_specialist[0]["payload"]

    assert benchmark_payload == specialist_payload
    assert benchmark_payload["messages"][0]["content"] == module._ollama_helper._SYSTEM_PROMPT


def test_measure_case_rejects_oversized_input_without_call(monkeypatch):
    module = _load_module(monkeypatch)
    captured = _patch_opener(monkeypatch, lambda req, timeout: _FakeResponse(b"{}"))
    case = module.Case("case_1", "test case", "x" * 500)
    result = module.measure_case(
        case, url="http://127.0.0.1:11434", settings=_settings(max_input_chars=100)
    )
    assert result["status"] == "input_rejected_max_input_chars"
    assert captured == []


def test_measure_case_abstains_on_empty_input(monkeypatch):
    module = _load_module(monkeypatch)
    captured = _patch_opener(monkeypatch, lambda req, timeout: _FakeResponse(b"{}"))
    case = module.Case("case_1", "test case", "   ")
    result = module.measure_case(case, url="http://127.0.0.1:11434", settings=_settings())
    assert result["status"] == "abstained_empty_input"
    assert captured == []


def test_measure_case_maps_connection_error(monkeypatch):
    module = _load_module(monkeypatch)

    def _broken(req: urllib.request.Request, timeout: float) -> _FakeResponse:
        raise urllib.error.URLError("connection refused")

    _patch_opener(monkeypatch, _broken)
    case = module.Case("case_1", "test case", "some input")
    result = module.measure_case(case, url="http://127.0.0.1:11434", settings=_settings())
    assert result["status"] == "ollama_error"
    assert "connection refused" in result["error"]


def test_measure_case_maps_http_exception_to_ollama_error(monkeypatch):
    module = _load_module(monkeypatch)

    def _not_http(req: urllib.request.Request, timeout: float) -> _FakeResponse:
        raise http.client.BadStatusLine("NOT-HTTP")

    _patch_opener(monkeypatch, _not_http)
    case = module.Case("case_1", "test case", "some input")
    result = module.measure_case(case, url="http://127.0.0.1:11434", settings=_settings())
    assert result["status"] == "ollama_error"
    assert "NOT-HTTP" in result["error"]


def _git_history_available(sha: str) -> bool:
    """True when the commit exists locally (false in shallow CI checkouts)."""
    git_bin = shutil.which("git")
    if git_bin is None:
        return False
    try:
        completed = subprocess.run(
            [git_bin, "cat-file", "-e", f"{sha}^{{commit}}"],
            cwd=ROOT,
            capture_output=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return completed.returncode == 0


def test_build_cases_from_repo_artifacts(monkeypatch, tmp_path: Path):
    module = _load_module(monkeypatch)
    if not _git_history_available("9cbf791"):
        pytest.skip("full git history required (shallow CI checkout)")
    pytest_log = tmp_path / "pytest.log"
    pytest_log.write_text("FAILED tests/test_x.py::test_y\n", encoding="utf-8")
    cases, skipped = module.build_cases(
        ROOT,
        pytest_log_path=pytest_log,
        only_ids=frozenset({"diff_pr60_ollama_helper", "src_cli_py", "pytest_full_log"}),
    )
    assert skipped == []
    by_id = {case.case_id: case for case in cases}
    assert set(by_id) == {"diff_pr60_ollama_helper", "src_cli_py", "pytest_full_log"}
    assert "ollama_helper" in by_id["diff_pr60_ollama_helper"].text
    assert "def main" in by_id["src_cli_py"].text
    assert by_id["pytest_full_log"].text == "FAILED tests/test_x.py::test_y\n"


def test_build_cases_unknown_ids_yield_nothing(monkeypatch):
    module = _load_module(monkeypatch)
    cases, skipped = module.build_cases(ROOT, only_ids=frozenset({"no_such_case"}))
    assert cases == []
    assert skipped == []


def test_check_ollama_server_finds_model_and_digest(monkeypatch):
    module = _load_module(monkeypatch)
    tags = json.dumps({"models": [{"model": "bonsai-2:4b", "digest": "abc123"}]}).encode("utf-8")
    _patch_opener(monkeypatch, lambda req, timeout: _FakeResponse(tags))
    info = module.check_ollama_server("http://127.0.0.1:11434", "bonsai-2:4b")
    assert info == {"model": "bonsai-2:4b", "digest": "abc123"}


def test_check_ollama_server_rejects_missing_model(monkeypatch):
    module = _load_module(monkeypatch)
    tags = json.dumps({"models": [{"model": "other:1b"}]}).encode("utf-8")
    _patch_opener(monkeypatch, lambda req, timeout: _FakeResponse(tags))
    with pytest.raises(module.BenchmarkError, match="not installed"):
        module.check_ollama_server("http://127.0.0.1:11434", "bonsai-2:4b")


def test_check_ollama_server_maps_http_exception(monkeypatch):
    module = _load_module(monkeypatch)

    def _not_http(req: urllib.request.Request, timeout: float) -> _FakeResponse:
        raise http.client.BadStatusLine("NOT-HTTP")

    _patch_opener(monkeypatch, _not_http)
    with pytest.raises(module.BenchmarkError, match="not reachable"):
        module.check_ollama_server("http://127.0.0.1:11434", "bonsai-2:4b")


def test_main_rejects_non_loopback_url(monkeypatch, capsys):
    module = _load_module(monkeypatch)
    assert module.main(["--url", "http://example.com:11434"]) == 1
    assert "127.0.0.1 or localhost" in capsys.readouterr().err


def test_main_returns_2_when_server_unavailable(monkeypatch):
    module = _load_module(monkeypatch)

    def _broken(req: urllib.request.Request, timeout: float) -> _FakeResponse:
        raise urllib.error.URLError("connection refused")

    _patch_opener(monkeypatch, _broken)
    assert module.main(["--skip-smoke"]) == 2


def test_write_reports_creates_json_and_markdown(monkeypatch, tmp_path: Path):
    module = _load_module(monkeypatch)
    report = {
        "generated_at": "2026-12-25T00:00:00+00:00",
        "environment": {"ollama_url": "http://127.0.0.1:11434", "model": "bonsai-2:4b"},
        "settings": {
            "max_input_chars": 100000,
            "timeout_seconds": 600.0,
            "max_output_tokens": 256,
        },
        "cases": [
            {
                "case_id": "case_1",
                "description": "test case",
                "status": "measured",
                "input_sha256": "deadbeef",
                "input_chars_raw": 100,
                "input_chars_redacted": 100,
                "A": {"input_tokens_proxy": 1000},
                "B": {
                    "latency_ms": 12.5,
                    "eval_count": 250,
                    "done_reason": "stop",
                    "summary": "summary text",
                },
                "token_reduction_ratio": 0.75,
                "facts": {
                    "total": 2,
                    "preserved": 1,
                    "lost_by_model": 1,
                    "lost_by_redaction": 0,
                    "preservation_ratio": 0.5,
                    "missing": ["KeyError"],
                },
            }
        ],
        "aggregate": {
            "cases_total": 1,
            "cases_measured": 1,
            "mean_token_reduction_ratio": 0.75,
            "mean_fact_preservation_ratio": 0.5,
            "mean_B_latency_ms": 12.5,
        },
        "specialist_smoke": {"status": "ok", "case_id": "case_1"},
    }
    json_path, md_path = module.write_reports(tmp_path, report)
    assert json_path.name == "ollama-helper-ab.json"
    assert md_path.name == "ollama-helper-ab.md"
    parsed = json.loads(json_path.read_text(encoding="utf-8"))
    assert parsed["cases"][0]["case_id"] == "case_1"
    markdown = md_path.read_text(encoding="utf-8")
    assert "case_1" in markdown
    assert "Ręczna ocena i werdykt" in markdown
    assert "summary text" in markdown


def test_render_markdown_uses_collision_proof_fence(monkeypatch):
    module = _load_module(monkeypatch)
    summary = "before\n```toml\nrouter: kind: tfidf\n```\nafter"
    report = {
        "generated_at": "2026-12-25T00:00:00+00:00",
        "environment": {"ollama_url": "http://127.0.0.1:11434", "model": "bonsai-2:4b"},
        "settings": {"max_input_chars": 100000, "timeout_seconds": 600.0, "max_output_tokens": 256},
        "cases": [
            {
                "case_id": "case_1",
                "description": "test case",
                "status": "measured",
                "input_sha256": "deadbeef",
                "input_chars_raw": 100,
                "input_chars_redacted": 100,
                "A": {"input_tokens_proxy": 1000},
                "B": {
                    "latency_ms": 12.5,
                    "eval_count": 250,
                    "done_reason": "stop",
                    "summary": summary,
                },
                "token_reduction_ratio": 0.75,
                "facts": {
                    "total": 0,
                    "preserved": 0,
                    "lost_by_model": 0,
                    "lost_by_redaction": 0,
                    "missing": [],
                },
            }
        ],
        "aggregate": {
            "cases_total": 1,
            "cases_measured": 1,
            "mean_token_reduction_ratio": 0.75,
            "mean_fact_preservation_ratio": None,
            "mean_B_latency_ms": 12.5,
        },
        "specialist_smoke": {"status": "ok", "case_id": "case_1"},
    }
    markdown = module._render_markdown(report)
    # The summary contains a triple-backtick fence, so the wrapper must use four.
    assert "````\n" in markdown
    assert summary in markdown
    plain = module._code_fence("no backticks here")
    assert plain == "```"
