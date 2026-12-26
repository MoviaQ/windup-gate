"""WG-051 A/B measurement: does the local ``ollama_helper`` really offload a big LLM?

Builds ~10 large, real input cases from repository artifacts (diffs of merged PRs,
a full pytest log with real failures, large source files) and for each case compares:

- A (baseline): the full input, as a big external LLM would receive it. Its token
  count is approximated with the local bonsai-2:4b tokenizer (``prompt_eval_count``
  of the same input); the big LLM is external, so this is an estimate, not a
  measurement of the big model.
- B (ollama_helper): summarization by the local Ollama server using the exact
  payload built by ``OllamaHelperSpecialist`` (same system prompt, same redaction
  via ``telemetry.redact_text``). The benchmark mirrors ``_call_ollama_chat`` but
  keeps the response metadata (``prompt_eval_count``, ``eval_count``, durations,
  ``done_reason``) that the specialist discards.

For every case it also checks preservation of key facts (exception names, file
paths with line numbers): present in the summary / lost by the model / already
removed by redaction before the model saw the input.

Writes ``reports/ollama-helper-ab.json`` (raw numbers) and
``reports/ollama-helper-ab.md`` (human-readable report). Requires a local loopback
Ollama server with the model installed; nothing leaves the machine.

Usage (from the repository root):

    .venv/bin/python benchmarks/eval_ollama_helper.py
    .venv/bin/python benchmarks/eval_ollama_helper.py --cases diff_pr60_ollama_helper,src_cli_py
    .venv/bin/python benchmarks/eval_ollama_helper.py --pytest-log /tmp/pytest.log
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import platform
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from windup_gate.specialists import ollama_helper as _ollama_helper
from windup_gate.telemetry import redact_text
from windup_gate.types import Request

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[1]
JSON_REPORT_NAME = "ollama-helper-ab.json"
MD_REPORT_NAME = "ollama-helper-ab.md"

# Real, large inputs built from fixed commits of merged PRs (present in any clone).
_DIFF_CASES: tuple[tuple[str, str, str], ...] = (
    ("diff_pr64_daemon_wire", "b7a35f9", "git diff of merged PR #64 (WG-036 daemon/wire)"),
    ("diff_pr60_ollama_helper", "9cbf791", "git diff of merged PR #60 (WG-050 ollama_helper)"),
    ("diff_pr61_select_tests", "76deb36", "git diff of merged PR #61 (WG-048 select_tests)"),
    ("diff_pr65_localize_error", "4a15def", "git diff of merged PR #65 (WG-049 localize_error)"),
)
_FILE_CASES: tuple[tuple[str, str], ...] = (
    ("src_server_py", "src/windup_gate/server.py"),
    ("src_cli_py", "src/windup_gate/cli.py"),
    ("src_config_py", "src/windup_gate/config.py"),
    ("src_ollama_helper_py", "src/windup_gate/specialists/ollama_helper.py"),
)
_LOG_CASE_ID = "git_log_p_2"
_LOG_CASE_SHA = "4a15def"
_PYTEST_CASE_ID = "pytest_full_log"

_ERROR_NAME_RE = re.compile(r"\b[A-Z][A-Za-z0-9_]*(?:Error|Exception|Warning)\b")
_PATH_LINE_RE = re.compile(r"\b([\w./-]+\.py):(\d+)\b")
_FRAME_RE = re.compile(r'File "([^"]+)", line (\d+)')
_BACKTICK_RUN_RE = re.compile(r"`+")
_MAX_MISSING_FACTS_REPORTED = 20


class BenchmarkError(RuntimeError):
    """Raised for unusable benchmark configuration or missing prerequisites."""


@dataclass(frozen=True)
class Case:
    """One large real input to compare variant A against variant B."""

    case_id: str
    description: str
    text: str


def _run_git(repo_root: Path, args: list[str]) -> str:
    git_bin = shutil.which("git")
    if git_bin is None:
        raise BenchmarkError("git executable not found")
    try:
        completed = subprocess.run(  # noqa: S603 - fixed git executable with shell=False
            [git_bin, *args],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=120,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise BenchmarkError(f"git {' '.join(args)} failed: {exc}") from exc
    return completed.stdout


def _run_pytest_log(repo_root: Path, timeout_seconds: float) -> tuple[str, int | None]:
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
        "--cov=windup_gate",
        "--cov-report=term-missing",
    ]
    try:
        completed = subprocess.run(  # noqa: S603 - fixed pytest executable with shell=False
            command,
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BenchmarkError(f"pytest run failed: {exc}") from exc
    # Failing tests are expected: the log is an input case with real error content.
    return completed.stdout + completed.stderr, completed.returncode


def build_cases(
    repo_root: Path,
    *,
    pytest_log_path: Path | None = None,
    pytest_timeout_seconds: float = 600.0,
    only_ids: frozenset[str] | None = None,
) -> tuple[list[Case], list[dict[str, str]]]:
    """Build input cases from repository artifacts; skipped cases carry a reason."""
    cases: list[Case] = []
    skipped: list[dict[str, str]] = []

    def wanted(case_id: str) -> bool:
        return only_ids is None or case_id in only_ids

    for case_id, sha, description in _DIFF_CASES:
        if not wanted(case_id):
            continue
        try:
            text = _run_git(repo_root, ["diff", f"{sha}^", sha])
        except BenchmarkError as exc:
            skipped.append({"case_id": case_id, "reason": str(exc)})
            continue
        cases.append(Case(case_id, description, text))

    if wanted(_LOG_CASE_ID):
        try:
            text = _run_git(repo_root, ["log", "-p", "-n", "2", _LOG_CASE_SHA])
        except BenchmarkError as exc:
            skipped.append({"case_id": _LOG_CASE_ID, "reason": str(exc)})
        else:
            cases.append(
                Case(_LOG_CASE_ID, f"git log -p -n 2 of {_LOG_CASE_SHA} (real history)", text)
            )

    if wanted(_PYTEST_CASE_ID):
        try:
            if pytest_log_path is not None:
                text = pytest_log_path.read_text(encoding="utf-8")
                description = f"captured pytest log from {pytest_log_path}"
            else:
                text, returncode = _run_pytest_log(repo_root, pytest_timeout_seconds)
                description = f"full pytest run (exit {returncode}) with coverage report"
        except (BenchmarkError, OSError) as exc:
            skipped.append({"case_id": _PYTEST_CASE_ID, "reason": str(exc)})
        else:
            cases.append(Case(_PYTEST_CASE_ID, description, text))

    for case_id, rel_path in _FILE_CASES:
        if not wanted(case_id):
            continue
        path = repo_root / rel_path
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            skipped.append({"case_id": case_id, "reason": f"cannot read {rel_path}: {exc}"})
            continue
        cases.append(Case(case_id, f"full source file {rel_path}", text))

    return cases, skipped


def extract_key_facts(text: str) -> list[str]:
    """Extract exact key facts (error names, path:line) that a summary must preserve."""
    facts: list[str] = []
    seen: set[str] = set()

    def add(fact: str) -> None:
        if fact not in seen:
            seen.add(fact)
            facts.append(fact)

    for match in _ERROR_NAME_RE.finditer(text):
        add(match.group(0))
    for match in _PATH_LINE_RE.finditer(text):
        add(f"{match.group(1)}:{match.group(2)}")
    for match in _FRAME_RE.finditer(text):
        add(f"{match.group(1)}:{match.group(2)}")
    return facts


def build_chat_payload(
    model: str, redacted_input: str, max_output_tokens: int, think: bool
) -> dict[str, Any]:
    """Payload identical to ``OllamaHelperSpecialist._call_ollama_chat``.

    The benchmark replicates the payload (and not the private call) only to keep
    the response metadata; ``tests/test_eval_ollama_helper.py`` asserts equality
    with the payload the specialist really sends.
    """
    return {
        "model": model,
        "stream": False,
        "think": think,
        "messages": [
            {"role": "system", "content": _ollama_helper._SYSTEM_PROMPT},
            {"role": "user", "content": redacted_input},
        ],
        "options": {"num_predict": max_output_tokens},
    }


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> None:
        raise BenchmarkError(f"Ollama returned unexpected redirect HTTP {code}")


def _post_json(url: str, payload: dict[str, Any], timeout_seconds: float) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(  # noqa: S310 - loopback URL validated by caller
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirectHandler())
    with opener.open(req, timeout=timeout_seconds) as response:
        raw = response.read()
    parsed = json.loads(raw.decode("utf-8"))
    if not isinstance(parsed, dict):
        raise BenchmarkError("Ollama response must be a JSON object")
    return parsed


def check_ollama_server(url: str, model: str) -> dict[str, str]:
    """Verify the loopback Ollama server and that the model is installed."""
    endpoint = f"{url}/api/tags"
    req = urllib.request.Request(endpoint, method="GET")  # noqa: S310
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirectHandler())
    try:
        with opener.open(req, timeout=15) as response:
            parsed = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, http.client.HTTPException) as exc:
        raise BenchmarkError(f"Ollama server not reachable at {url}: {exc}") from exc
    models = parsed.get("models") if isinstance(parsed, dict) else None
    if not isinstance(models, list):
        raise BenchmarkError(f"Ollama /api/tags returned unexpected payload at {url}")
    for entry in models:
        if not isinstance(entry, dict):
            continue
        if entry.get("model") == model or entry.get("name") == model:
            digest = entry.get("digest", "")
            return {"model": model, "digest": str(digest)}
    installed = ", ".join(
        str(entry.get("model", entry.get("name", "?")))
        for entry in models
        if isinstance(entry, dict)
    )
    raise BenchmarkError(f"model {model!r} is not installed on {url}; installed: {installed}")


def measure_case(
    case: Case,
    *,
    url: str,
    settings: _ollama_helper.OllamaHelperSettings,
) -> dict[str, Any]:
    """Run variants A and B for one case and collect comparable numbers."""
    request = Request(text=case.text)
    raw_input = _ollama_helper._build_input_text(request)
    result: dict[str, Any] = {
        "case_id": case.case_id,
        "description": case.description,
        "input_sha256": hashlib.sha256(case.text.encode("utf-8")).hexdigest(),
        "input_chars_raw": len(case.text),
    }
    if not raw_input:
        result["status"] = "abstained_empty_input"
        return result
    if len(raw_input) > settings.max_input_chars:
        # Same fail-closed behavior as the specialist: no silent truncation.
        result["status"] = "input_rejected_max_input_chars"
        result["max_input_chars"] = settings.max_input_chars
        return result

    redacted_input = redact_text(raw_input, redact_secrets=True, redact_paths=True)
    result["status"] = "measured"
    result["input_chars_redacted"] = len(redacted_input)

    payload = build_chat_payload(
        settings.model, redacted_input, settings.max_output_tokens, settings.think
    )
    start = time.perf_counter()
    try:
        response = _post_json(f"{url}/api/chat", payload, settings.timeout_seconds)
    except (OSError, ValueError, http.client.HTTPException, BenchmarkError) as exc:
        result["status"] = "ollama_error"
        result["error"] = str(exc)
        return result
    latency_ms = (time.perf_counter() - start) * 1000

    message = response.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content.strip():
        result["status"] = "ollama_error"
        result["error"] = "Ollama response missing nonempty message.content"
        return result
    summary = content.strip()

    input_tokens = response.get("prompt_eval_count")
    summary_tokens = response.get("eval_count")
    result["B"] = {
        "latency_ms": round(latency_ms, 1),
        "prompt_eval_count": input_tokens,
        "eval_count": summary_tokens,
        "prompt_eval_duration_ms": _millis(response.get("prompt_eval_duration")),
        "eval_duration_ms": _millis(response.get("eval_duration")),
        "total_duration_ms": _millis(response.get("total_duration")),
        "done_reason": response.get("done_reason"),
        "summary_chars": len(summary),
        "summary": summary,
    }
    result["A"] = {
        # The big LLM is external; its tokenizer is unavailable locally. The token
        # count of the same (redacted) input with the bonsai-2:4b tokenizer is the
        # closest local proxy and is labeled as an estimate in the report.
        "input_tokens_proxy": input_tokens,
        "token_note": "proxy: bonsai-2:4b tokenizer on the redacted input (prompt_eval_count)",
    }
    if isinstance(input_tokens, int) and isinstance(summary_tokens, int) and input_tokens > 0:
        result["token_reduction_ratio"] = round(1 - summary_tokens / input_tokens, 4)

    facts = extract_key_facts(raw_input)
    fact_stats = {
        "total": len(facts),
        "preserved": 0,
        "lost_by_model": 0,
        "lost_by_redaction": 0,
        "missing": [],
    }
    for fact in facts:
        if fact in summary:
            fact_stats["preserved"] += 1
        elif fact in redacted_input:
            fact_stats["lost_by_model"] += 1
            if len(fact_stats["missing"]) < _MAX_MISSING_FACTS_REPORTED:
                fact_stats["missing"].append(fact)
        else:
            fact_stats["lost_by_redaction"] += 1
    if fact_stats["total"] > 0:
        fact_stats["preservation_ratio"] = round(fact_stats["preserved"] / fact_stats["total"], 4)
    result["facts"] = fact_stats
    return result


def _millis(nanoseconds: Any) -> float | None:
    if isinstance(nanoseconds, bool) or not isinstance(nanoseconds, (int, float)):
        return None
    return round(nanoseconds / 1_000_000, 1)


def _code_fence(text: str) -> str:
    """Backtick fence longer than any backtick run in text (injection-safe Markdown)."""
    longest_run = max((len(match.group(0)) for match in _BACKTICK_RUN_RE.finditer(text)), default=0)
    return "`" * max(3, longest_run + 1)


def specialist_smoke_test(
    cases: list[Case], *, settings: _ollama_helper.OllamaHelperSettings
) -> dict[str, Any]:
    """Run the real OllamaHelperSpecialist on the smallest measurable case."""
    measurable = [c for c in cases if 0 < len(c.text) <= settings.max_input_chars]
    if not measurable:
        return {"status": "skipped_no_case"}
    case = min(measurable, key=lambda c: len(c.text))
    specialist = _ollama_helper.OllamaHelperSpecialist(settings)
    start = time.perf_counter()
    try:
        outcome = specialist.run(Request(text=case.text))
    except Exception as exc:  # noqa: BLE001 - report any specialist failure in the report
        return {
            "status": "error",
            "case_id": case.case_id,
            "error": f"{type(exc).__name__}: {exc}",
        }
    latency_ms = (time.perf_counter() - start) * 1000
    return {
        "status": "ok" if outcome.accepted else "abstained",
        "case_id": case.case_id,
        "accepted": outcome.accepted,
        "reason": outcome.reason,
        "latency_ms": round(latency_ms, 1),
        "note_chars": sum(len(item.content) for item in outcome.context),
        "model_version": outcome.model_version,
    }


def _aggregate(results: list[dict[str, Any]]) -> dict[str, Any]:
    measured = [r for r in results if r.get("status") == "measured"]
    reductions = [r["token_reduction_ratio"] for r in measured if "token_reduction_ratio" in r]
    preservation = [
        r["facts"]["preservation_ratio"] for r in measured if "preservation_ratio" in r["facts"]
    ]
    latencies = [r["B"]["latency_ms"] for r in measured]
    return {
        "cases_total": len(results),
        "cases_measured": len(measured),
        "mean_token_reduction_ratio": round(sum(reductions) / len(reductions), 4)
        if reductions
        else None,
        "mean_fact_preservation_ratio": round(sum(preservation) / len(preservation), 4)
        if preservation
        else None,
        "mean_B_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else None,
        "total_B_latency_ms": round(sum(latencies), 1) if latencies else None,
    }


def write_reports(
    output_dir: Path,
    report: dict[str, Any],
) -> tuple[Path, Path]:
    """Write the raw JSON report and the human-readable Markdown report."""
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / JSON_REPORT_NAME
    md_path = output_dir / MD_REPORT_NAME
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(_render_markdown(report), encoding="utf-8")
    return json_path, md_path


def _render_markdown(report: dict[str, Any]) -> str:
    env = report["environment"]
    settings = report["settings"]
    aggregate = report["aggregate"]
    lines = [
        "# WG-051 — pomiar A/B: `ollama_helper` (bonsai-2:4b) vs pełne wejście",
        "",
        f"Data pomiaru: {report['generated_at']}  ",
        f"Odtworzenie: `.venv/bin/python benchmarks/eval_ollama_helper.py` "
        f"(URL `{env['ollama_url']}`, model `{env['model']}`)",
        "",
        "> Sekcje „Metoda”, „Wyniki” i „Szczegóły” generuje skrypt "
        "`benchmarks/eval_ollama_helper.py`. Sekcję „Ręczna ocena i werdykt” dopisuje się po "
        "przeglądzie streszczeń; ponowne uruchomienie skryptu nadpisuje plik, więc przegląd "
        "trzeba wtedy powtórzyć.",
        "",
        "## Metoda",
        "",
        "- Przypadki to duże, realne wejścia z artefaktów repo: diffy scalonych PR-ów "
        "(commity o stałych SHA), pełny log pytest z rzeczywistymi błędami, log git "
        "i duże pliki źródłowe.",
        "- **A (baseline):** pełne wejście bez `ollama_helper`. Duży LLM jest zewnętrzny, więc "
        "liczba tokenów jest **szacunkiem**: `prompt_eval_count` tego samego "
        "(zredagowanego) wejścia tokenizerem lokalnego `bonsai-2:4b`.",
        "- **B (z `ollama_helper`):** streszczenie z lokalnego Ollama z payloadem identycznym jak "
        "w `OllamaHelperSpecialist` (ten sam system prompt i redakcja `redact_text`); "
        "tokeny i czasy z metadanych odpowiedzi `/api/chat`.",
        "- Fakty kluczowe (nazwy błędów/wyjątków, ścieżki plików z numerami linii) są wyciągane z "
        "wejścia i sprawdzane w streszczeniu: zachowane / zgubione przez model / już usunięte "
        "przez redakcję przed wysłaniem do modelu.",
        f"- Ustawienia pomiaru: `max_input_chars={settings['max_input_chars']}` "
        f"(domyślny produkcyjny: 8000), `timeout_seconds={settings['timeout_seconds']}` "
        f"(domyślny produkcyjny: 15), `max_output_tokens={settings['max_output_tokens']}` "
        "(domyślny produkcyjny), `think=false`.",
        "- Czas wariantu A nie jest mierzony lokalnie (zewnętrzny duży LLM); redukcja tokenów "
        "jest proxy dla czasu i kosztu po stronie dużego modelu, a czas B to lokalny narzut.",
        "",
        "## Wyniki",
        "",
        f"Przypadki: {aggregate['cases_measured']}/{aggregate['cases_total']} zmierzone.  ",
        f"Średnia redukcja tokenów: {aggregate['mean_token_reduction_ratio']}.  ",
        f"Średnie zachowanie faktów: {aggregate['mean_fact_preservation_ratio']}.  ",
        f"Średni czas B: {aggregate['mean_B_latency_ms']} ms.",
        "",
        "| Przypadek | Znaki | Tokeny A (szac.) | Tokeny B | Redukcja | Czas B ms | Fakty |",
        "|---|---|---|---|---|---|---|",
    ]
    for result in report["cases"]:
        if result.get("status") != "measured":
            lines.append(
                f"| {result['case_id']} | — | — | — | — | — | status: {result.get('status')} |"
            )
            continue
        facts = result["facts"]
        preservation = facts.get("preservation_ratio", "—")
        lines.append(
            f"| {result['case_id']} | {result['input_chars_raw']} | "
            f"{result['A']['input_tokens_proxy']} | {result['B']['eval_count']} | "
            f"{result.get('token_reduction_ratio', '—')} | {result['B']['latency_ms']} | "
            f"{facts['preserved']}/{facts['total']} ({preservation}) |"
        )
    lines += [
        "",
        "## Szczegóły przypadków",
        "",
    ]
    for result in report["cases"]:
        lines.append(f"### {result['case_id']}")
        lines.append("")
        lines.append(f"- Opis: {result['description']}")
        if result.get("status") != "measured":
            lines.append(f"- Status: {result.get('status')} {result.get('error', '')}".rstrip())
            lines.append("")
            continue
        lines.append(f"- SHA-256 wejścia: `{result['input_sha256']}`")
        lines.append(
            f"- Znaki: surowe {result['input_chars_raw']}, "
            f"po redakcji {result['input_chars_redacted']}"
        )
        lines.append(f"- `done_reason`: {result['B']['done_reason']}")
        facts = result["facts"]
        lines.append(
            f"- Fakty: {facts['preserved']}/{facts['total']} zachowane, "
            f"{facts['lost_by_model']} zgubione przez model, "
            f"{facts['lost_by_redaction']} usunięte przez redakcję"
        )
        if facts["missing"]:
            lines.append(f"- Zgubione fakty: {', '.join(facts['missing'])}")
        lines.append("")
        lines.append("<details><summary>streszczenie (B)</summary>")
        lines.append("")
        fence = _code_fence(result["B"]["summary"])
        lines.append(fence)
        lines.append(result["B"]["summary"])
        lines.append(fence)
        lines.append("</details>")
        lines.append("")
    smoke = report.get("specialist_smoke", {})
    smoke_line = f"Status: {smoke.get('status')}"
    if smoke.get("case_id"):
        smoke_line += f" (przypadek `{smoke['case_id']}`)"
    if smoke.get("error"):
        smoke_line += f" — {smoke['error']}"
    lines += [
        "## Smoke test klasy `OllamaHelperSpecialist`",
        "",
        smoke_line,
        "",
        "## Ręczna ocena i werdykt",
        "",
        "_Do uzupełnienia po przeglądzie streszczeń._",
        "",
    ]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="WG-051 A/B measurement of the local ollama_helper on large real inputs."
    )
    parser.add_argument(
        "--url", default=_ollama_helper.DEFAULT_OLLAMA_URL, help="loopback Ollama URL"
    )
    parser.add_argument("--model", default=_ollama_helper.DEFAULT_OLLAMA_MODEL, help="Ollama model")
    parser.add_argument("--repo", type=Path, default=DEFAULT_REPO_ROOT, help="repository root")
    parser.add_argument(
        "--output-dir", type=Path, default=None, help="report directory (default: <repo>/reports)"
    )
    parser.add_argument(
        "--max-input-chars",
        type=int,
        default=100_000,
        help="max_input_chars override (production default: 8000)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=600.0,
        help="per-request timeout in seconds (production default is 15)",
    )
    parser.add_argument(
        "--max-output-tokens",
        type=int,
        default=_ollama_helper.DEFAULT_MAX_OUTPUT_TOKENS,
        help="num_predict for the summary (production default: 256)",
    )
    parser.add_argument(
        "--pytest-log",
        type=Path,
        default=None,
        help="reuse a captured pytest log instead of running pytest",
    )
    parser.add_argument(
        "--pytest-timeout", type=float, default=600.0, help="timeout for the pytest case in seconds"
    )
    parser.add_argument(
        "--cases", default=None, help="comma-separated case ids to limit the measurement"
    )
    parser.add_argument(
        "--skip-smoke", action="store_true", help="skip the OllamaHelperSpecialist smoke test"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = args.repo.resolve()
    output_dir = (args.output_dir or repo_root / "reports").resolve()

    try:
        url = _ollama_helper._validate_loopback_url(args.url)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    try:
        settings = _ollama_helper.OllamaHelperSettings(
            model=args.model,
            url=url,
            timeout_seconds=args.timeout,
            max_input_chars=args.max_input_chars,
            max_output_tokens=args.max_output_tokens,
            think=False,
        )
    except ValueError as exc:
        print(f"error: invalid settings: {exc}", file=sys.stderr)
        return 1

    try:
        model_info = check_ollama_server(url, settings.model)
    except BenchmarkError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    only_ids = frozenset(args.cases.split(",")) if args.cases else None
    cases, skipped = build_cases(
        repo_root,
        pytest_log_path=args.pytest_log,
        pytest_timeout_seconds=args.pytest_timeout,
        only_ids=only_ids,
    )
    if not cases:
        print("error: no input cases could be built", file=sys.stderr)
        for entry in skipped:
            print(f"  {entry['case_id']}: {entry['reason']}", file=sys.stderr)
        return 1

    results: list[dict[str, Any]] = [
        {**entry, "status": "case_build_failed", "error": entry["reason"]} for entry in skipped
    ]
    for case in cases:
        print(f"measuring {case.case_id} ({len(case.text)} chars)...", file=sys.stderr)
        results.append(measure_case(case, url=url, settings=settings))

    smoke = (
        {"status": "skipped_by_flag"}
        if args.skip_smoke
        else specialist_smoke_test(cases, settings=settings)
    )

    report = {
        "task": "WG-051",
        "generated_by": "benchmarks/eval_ollama_helper.py",
        "generated_at": datetime.now(UTC).isoformat(),
        "environment": {
            "ollama_url": url,
            "model": model_info["model"],
            "model_digest": model_info["digest"],
            "python": platform.python_version(),
            "platform": platform.platform(),
        },
        "settings": {
            "max_input_chars": settings.max_input_chars,
            "timeout_seconds": settings.timeout_seconds,
            "max_output_tokens": settings.max_output_tokens,
            "think": settings.think,
            "production_defaults": {
                "max_input_chars": _ollama_helper.DEFAULT_MAX_INPUT_CHARS,
                "timeout_seconds": _ollama_helper.DEFAULT_TIMEOUT_SECONDS,
                "max_output_tokens": _ollama_helper.DEFAULT_MAX_OUTPUT_TOKENS,
            },
        },
        "cases": results,
        "aggregate": _aggregate(results),
        "specialist_smoke": smoke,
        "measured": True,
    }
    json_path, md_path = write_reports(output_dir, report)
    print(f"JSON report: {json_path}")
    print(f"Markdown report: {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
