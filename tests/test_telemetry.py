import json
import os
import stat
from pathlib import Path

import pytest

from windup_gate.cli import main
from windup_gate.data import load_splits
from windup_gate.gate import Gate
from windup_gate.telemetry import (
    _REPO_ROOT,
    DEFAULT_LOG_PATH,
    DEFAULT_SOURCE,
    TelemetryLogger,
    export_samples,
    redact_text,
)
from windup_gate.types import (
    LEGACY_V1_LABELS,
    ContextItem,
    Prediction,
    Request,
    SpecialistMode,
    SpecialistOutcome,
)


class _StubRouter:
    labels: tuple[str, ...] = LEGACY_V1_LABELS

    model_version = "stub-v1"

    def __init__(self, label: str = "code_help", score: float = 0.85, margin: float = 0.5) -> None:
        self._prediction = Prediction(label, score, margin, "stub-v1", {label: score}, True)

    def predict(self, text: str) -> Prediction:
        return self._prediction


class _StubSpecialist:
    name: str = "code_help"
    mode: SpecialistMode = "enrich"

    def __init__(self, latency_ms: float | None = 12.34) -> None:
        self.latency_ms = latency_ms

    def can_handle(self, request: Request) -> str | None:
        return None

    def run(self, request: Request) -> SpecialistOutcome:
        return SpecialistOutcome(
            specialist=self.name,
            mode=self.mode,
            accepted=True,
            reason="context_ready",
            model_version="stub-grep-1",
            context=(ContextItem(kind="file_path", source="stub", path="src/app.py"),),
            latency_ms=self.latency_ms,
        )


def test_default_gate_does_not_write_telemetry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    gate = Gate(_StubRouter())
    decision = gate.analyze(Request("Pomóż z kodem"))
    assert decision.route == "assist"
    assert not (tmp_path / DEFAULT_LOG_PATH).exists()


def test_redact_text_masks_secrets_and_paths():
    raw = (
        "Key sk-proj1234567890abcdef stripe sk_live_51H1234567890abcdef "
        "env OPENAI_API_KEY=supersecretvalue123 MY_TOKEN=abcdef123456 "
        "token ghp_1234567890abcdefghij "
        "pat github_pat_1234567890_abcdef AWS AKIAIOSFODNN7EXAMPLE "
        "db postgres://admin:hunter2@db.internal/app "
        "Authorization: Bearer eyJhbGciOi.abc.def password=supersecret "
        "api_key: my_secret_value /Users/alice/project/secret.py "
        "/home/bob/.ssh/id_rsa file:///Users/alice/doc.md file:///home/bob/key.pem "
        "~/notes.txt C:\\Users\\carol\\file.txt C:/Users/dave/config.toml "
        "url https://example.com/home/docs"
    )
    redacted = redact_text(raw)
    for sensitive in (
        "sk-proj1234567890abcdef",
        "sk_live_51H1234567890abcdef",
        "supersecretvalue123",
        "abcdef123456",
        "ghp_1234567890abcdefghij",
        "github_pat_1234567890_abcdef",
        "AKIAIOSFODNN7EXAMPLE",
        "hunter2",
        "eyJhbGciOi.abc.def",
        "supersecret",
        "my_secret_value",
        "/Users/alice/project/secret.py",
        "/home/bob/.ssh/id_rsa",
        "file:///Users/alice/doc.md",
        "file:///home/bob/key.pem",
        "~/notes.txt",
        "C:\\Users\\carol\\file.txt",
        "C:/Users/dave/config.toml",
    ):
        assert sensitive not in redacted
    assert "api_key: [REDACTED_SECRET]" in redacted
    assert "[REDACTED_SECRET]" in redacted
    assert "[REDACTED_PATH]" in redacted
    assert "https://example.com/home/docs" in redacted


def test_redact_text_masks_private_key_block():
    raw = (
        "before\n-----BEGIN RSA PRIVATE KEY-----\n"
        "MIIEowIBAAKCAQ\n-----END RSA PRIVATE KEY-----\nafter"
    )
    redacted = redact_text(raw)
    assert "MIIEowIBAAKCAQ" not in redacted
    assert "before" in redacted
    assert "after" in redacted
    assert "[REDACTED_SECRET]" in redacted

    unclosed = "before\n-----BEGIN PRIVATE KEY-----\nMIIEowIBAAKCAQ"
    redacted_unclosed = redact_text(unclosed)
    assert "MIIEowIBAAKCAQ" not in redacted_unclosed
    assert "before" in redacted_unclosed
    assert "[REDACTED_SECRET]" in redacted_unclosed


def test_redact_text_can_keep_paths_while_masking_secrets():
    raw = "Check /Users/alice/repo/app.py with key sk-1234567890abcdef"
    redacted = redact_text(raw, redact_paths=False)
    assert "/Users/alice/repo/app.py" in redacted
    assert "sk-1234567890abcdef" not in redacted


def test_gate_logs_decision_with_redaction_and_specialist_latency(tmp_path: Path):
    log_path = tmp_path / "private" / "logs.jsonl"
    logger = TelemetryLogger(log_path)
    gate = Gate(
        _StubRouter("code_help"),
        specialists={"code_help": _StubSpecialist(latency_ms=17.5)},
        telemetry=logger,
    )
    prompt = "Sprawdź błąd w /Users/alice/app.py, klucz sk-1234567890abcdef"
    decision = gate.analyze(Request(prompt))

    assert decision.route == "enrich"
    assert decision.request.text == prompt
    assert log_path.exists()

    rows = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1
    entry = rows[0]
    assert entry["prompt_length"] == len(prompt)
    assert "sk-1234567890abcdef" not in entry["text"]
    assert "/Users/alice/app.py" not in entry["text"]
    assert entry["route"] == "enrich"
    assert entry["reason"] == "context_ready"
    assert entry["handler"] == "code_help"
    assert entry["completed"] is False
    assert entry["specialist_latency_ms"] == 17.5
    assert entry["prediction"]["label"] == "code_help"
    assert entry["timestamp"].endswith("+00:00") or entry["timestamp"].endswith("Z")


def test_telemetry_no_text_omits_prompt_content(tmp_path: Path):
    log_path = tmp_path / "logs.jsonl"
    logger = TelemetryLogger(log_path, store_text=False)
    gate = Gate(_StubRouter("translate"), telemetry=logger)
    prompt = "Przetłumacz tajne zdanie"
    gate.analyze(Request(prompt))

    entry = json.loads(log_path.read_text(encoding="utf-8").strip())
    assert entry["text"] is None
    assert entry["prompt_length"] == len(prompt)
    assert entry["specialist_latency_ms"] is None


def test_telemetry_oserror_does_not_block_routing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    bad_path = tmp_path / "not_a_dir"
    bad_path.write_text("file", encoding="utf-8")
    logger = TelemetryLogger(bad_path / "logs.jsonl")
    gate = Gate(_StubRouter("translate"), telemetry=logger)

    decision = gate.analyze(Request("Przetłumacz to"))
    assert decision.route == "assist"
    stderr = capsys.readouterr().err
    assert "Telemetry" in stderr


def test_export_samples_deduplicates_and_matches_load_splits(tmp_path: Path):
    log_path = tmp_path / "logs.jsonl"
    logger = TelemetryLogger(log_path)
    gate = Gate(_StubRouter("translate"), telemetry=logger)

    prompts = [
        "Przetłumacz zdanie 1",
        "  przetłumacz   zdanie 1 ",  # duplicate after normalization
        "Przetłumacz zdanie 2",
        "Przetłumacz zdanie 3",
        "Przetłumacz zdanie 4",
        "Przetłumacz zdanie 5",
        "Przetłumacz zdanie 6",
    ]
    for text in prompts:
        gate.analyze(Request(text))
    TelemetryLogger(log_path, store_text=False).record(
        Request("Bez tekstu"), Gate(_StubRouter("translate")).analyze(Request("Bez tekstu"))
    )

    out_path = tmp_path / "exported.jsonl"
    summary = export_samples(log_path, out_path, source=DEFAULT_SOURCE)
    assert summary["exported"] == 6
    assert summary["skipped_empty"] == 1
    assert summary["skipped_duplicates"] == 1

    records = [json.loads(line) for line in out_path.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 6
    assert all(r["source"] == "user-real-v1" for r in records)
    assert all(r["group_id"].startswith("real-") for r in records)
    assert all(r["id"].startswith("real-") for r in records)
    assert all(r["label"] == "" for r in records)
    assert all(r["suggested_label"] == "translate" for r in records)

    with pytest.raises(FileExistsError):
        export_samples(log_path, out_path)

    split_dir = tmp_path / "dataset"
    split_dir.mkdir()
    labels = ["translate", "other"]
    for idx, rec in enumerate(records):
        rec["label"] = labels[idx % 2]
    for name, chunk in (
        ("train", records[0:2]),
        ("validation", records[2:4]),
        ("test", records[4:6]),
    ):
        (split_dir / f"{name}.jsonl").write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in chunk) + "\n",
            encoding="utf-8",
        )
    splits = load_splits(split_dir)
    assert len(splits["train"]) == 2
    assert splits["train"][0].source == "user-real-v1"


def test_export_samples_rejects_public_repo_directories(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    log_path = tmp_path / "logs.jsonl"
    log_path.write_text("", encoding="utf-8")
    for forbidden in (
        Path("data/demo/leak.jsonl"),
        Path("data/curated/leak.jsonl"),
        Path("reports/leak.jsonl"),
    ):
        with pytest.raises(ValueError, match="public"):
            export_samples(log_path, forbidden)
        with pytest.raises(ValueError, match="public"):
            TelemetryLogger(forbidden)

    monkeypatch.chdir(_REPO_ROOT / "src")
    with pytest.raises(ValueError, match="public"):
        export_samples(log_path, Path("../data/demo/leak.jsonl"))
    with pytest.raises(ValueError, match="public"):
        TelemetryLogger(Path("../data/demo/logs.jsonl"))


@pytest.mark.skipif(os.name != "posix", reason="POSIX file permission bits")
def test_private_permissions_do_not_chmod_existing_parent_and_tighten_files(tmp_path: Path):
    existing_dir = tmp_path / "existing"
    existing_dir.mkdir(mode=0o755)
    existing_dir.chmod(0o755)
    log_path = existing_dir / "logs.jsonl"
    log_path.write_text("", encoding="utf-8")
    log_path.chmod(0o644)

    logger = TelemetryLogger(log_path)
    gate = Gate(_StubRouter("translate"), telemetry=logger)
    gate.analyze(Request("Przetłumacz to"))

    assert stat.S_IMODE(existing_dir.stat().st_mode) == 0o755
    assert stat.S_IMODE(log_path.stat().st_mode) == 0o600

    new_parent = tmp_path / "new_private" / "nested"
    nested_log = new_parent / "logs.jsonl"
    Gate(_StubRouter("translate"), telemetry=TelemetryLogger(nested_log)).analyze(
        Request("Nowy log")
    )
    assert stat.S_IMODE((tmp_path / "new_private").stat().st_mode) == 0o700
    assert stat.S_IMODE(new_parent.stat().st_mode) == 0o700
    assert stat.S_IMODE(nested_log.stat().st_mode) == 0o600

    out_path = existing_dir / "exported.jsonl"
    export_samples(nested_log, out_path)
    assert stat.S_IMODE(existing_dir.stat().st_mode) == 0o755
    assert stat.S_IMODE(out_path.stat().st_mode) == 0o600


def test_telemetry_handles_lone_surrogate_and_nan_without_crashing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    log_path = tmp_path / "logs.jsonl"
    logger = TelemetryLogger(log_path)
    gate = Gate(_StubRouter("translate"), telemetry=logger)

    decision = gate.analyze(Request("hi \ud800"))
    assert decision.route == "assist"
    row = json.loads(log_path.read_text(encoding="utf-8").strip())
    assert row["text"] == "hi \ud800"

    export_path = tmp_path / "surrogate_export.jsonl"
    summary = export_samples(log_path, export_path)
    assert summary["exported"] == 1
    exported = json.loads(export_path.read_text(encoding="utf-8").strip())
    assert exported["text"] == "hi \ud800"

    nan_gate = Gate(_StubRouter("translate", score=float("nan")), telemetry=logger)
    nan_decision = nan_gate.analyze(Request("Przetłumacz"))
    assert nan_decision.route == "fallback"
    stderr = capsys.readouterr().err
    assert "Telemetry write failed (ValueError)" in stderr


def test_export_samples_validation_and_limit(tmp_path: Path):
    log_path = tmp_path / "logs.jsonl"
    logger = TelemetryLogger(log_path)
    gate = Gate(_StubRouter("translate"), telemetry=logger)
    for i in range(3):
        gate.analyze(Request(f"Prompt numer {i}"))

    with pytest.raises(ValueError, match="source"):
        export_samples(log_path, tmp_path / "out.jsonl", source="  ")
    with pytest.raises(ValueError, match="limit"):
        export_samples(log_path, tmp_path / "out.jsonl", limit=0)

    summary = export_samples(log_path, tmp_path / "limited.jsonl", limit=2)
    assert summary["exported"] == 2
    assert len((tmp_path / "limited.jsonl").read_text(encoding="utf-8").splitlines()) == 2


def test_cli_telemetry_flags_and_daemon_rejection(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    log_path = tmp_path / "cli_logs.jsonl"
    assert (
        main(
            [
                "analyze",
                "Jaki to język? /Users/alice/app.py sk-1234567890abcdef",
                "--telemetry-log",
                str(log_path),
                "--telemetry-keep-paths",
            ]
        )
        == 0
    )
    _ = json.loads(capsys.readouterr().out)
    entry = json.loads(log_path.read_text(encoding="utf-8").strip())
    assert "/Users/alice/app.py" in entry["text"]
    assert "sk-1234567890abcdef" not in entry["text"]

    no_text_log = tmp_path / "no_text.jsonl"
    assert (
        main(
            [
                "preflight",
                "Tajne polecenie",
                "--telemetry-log",
                str(no_text_log),
                "--telemetry-no-text",
            ]
        )
        == 0
    )
    _ = json.loads(capsys.readouterr().out)
    assert json.loads(no_text_log.read_text(encoding="utf-8").strip())["text"] is None

    with pytest.raises(SystemExit) as exc:
        main(
            [
                "preflight",
                "Test",
                "--url",
                "http://127.0.0.1:8765",
                "--telemetry-log",
                str(log_path),
            ]
        )
    assert exc.value.code == 2


def test_cli_preflight_telemetry_and_export_logs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    log_path = tmp_path / "private" / "logs.jsonl"
    assert main(["preflight", "Jaki to język?"]) == 0
    _ = json.loads(capsys.readouterr().out)
    assert not log_path.exists()

    code = main(
        [
            "preflight",
            "Jaki to język? key sk-1234567890abcdef",
            "--telemetry-log",
            str(log_path),
        ]
    )
    assert code == 0
    _ = json.loads(capsys.readouterr().out)
    assert log_path.exists()
    raw_log = log_path.read_text(encoding="utf-8")
    assert "sk-1234567890abcdef" not in raw_log

    out_path = tmp_path / "private" / "to-label.jsonl"
    assert (
        main(
            [
                "export-logs",
                "--input",
                str(log_path),
                "--output",
                str(out_path),
                "--source",
                "user-real-v1",
            ]
        )
        == 0
    )
    summary = json.loads(capsys.readouterr().out)
    assert summary["exported"] == 1
    row = json.loads(out_path.read_text(encoding="utf-8").strip())
    assert row["source"] == "user-real-v1"
    assert row["group_id"].startswith("real-")
