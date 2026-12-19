import json
from pathlib import Path

import pytest

from windup_gate.cli import main
from windup_gate.data import load_splits
from windup_gate.gate import Gate
from windup_gate.telemetry import (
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
        "Key sk-proj1234567890abcdef token ghp_1234567890abcdefghij "
        "pat github_pat_1234567890_abcdef AWS AKIAIOSFODNN7EXAMPLE "
        "Authorization: Bearer eyJhbGciOi.abc.def password=supersecret "
        "api_key: my_secret_value /Users/alice/project/secret.py "
        "/home/bob/.ssh/id_rsa ~/notes.txt C:\\Users\\carol\\file.txt"
    )
    redacted = redact_text(raw)
    for sensitive in (
        "sk-proj1234567890abcdef",
        "ghp_1234567890abcdefghij",
        "github_pat_1234567890_abcdef",
        "AKIAIOSFODNN7EXAMPLE",
        "eyJhbGciOi.abc.def",
        "supersecret",
        "my_secret_value",
        "/Users/alice/project/secret.py",
        "/home/bob/.ssh/id_rsa",
        "~/notes.txt",
        "C:\\Users\\carol\\file.txt",
    ):
        assert sensitive not in redacted
    assert "[REDACTED_SECRET]" in redacted
    assert "[REDACTED_PATH]" in redacted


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
    # Original request text on Decision is never mutated or truncated.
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
    # Also append an entry with text=None to ensure it is skipped.
    TelemetryLogger(log_path, store_text=False).record(
        Request("Bez tekstu"), Gate(_StubRouter("translate")).analyze(Request("Bez tekstu"))
    )

    out_path = tmp_path / "exported.jsonl"
    summary = export_samples(log_path, out_path, source=DEFAULT_SOURCE)
    assert summary["exported"] == 6
    assert summary["skipped_empty"] >= 1
    assert summary["skipped_duplicates"] == 1

    records = [json.loads(line) for line in out_path.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 6
    assert all(r["source"] == "user-real-v1" for r in records)
    assert all(r["group_id"].startswith("real-") for r in records)
    assert all(r["id"].startswith("real-") for r in records)
    assert all(r["label"] == "" for r in records)
    assert all(r["suggested_label"] == "translate" for r in records)

    # Cannot overwrite without force=True
    with pytest.raises(FileExistsError):
        export_samples(log_path, out_path)

    # Once manually labeled and split into train/validation/test, load_splits accepts it.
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


def test_export_samples_rejects_public_repo_directories(tmp_path: Path):
    log_path = tmp_path / "logs.jsonl"
    log_path.write_text("", encoding="utf-8")
    for forbidden in (
        Path("data/demo/leak.jsonl"),
        Path("data/curated/leak.jsonl"),
        Path("reports/leak.jsonl"),
    ):
        with pytest.raises(ValueError, match="public"):
            export_samples(log_path, forbidden)


def test_cli_preflight_telemetry_and_export_logs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    log_path = tmp_path / "private" / "logs.jsonl"
    # Without --telemetry-log, nothing is written.
    assert main(["preflight", "Jaki to język?"]) == 0
    _ = json.loads(capsys.readouterr().out)
    assert not log_path.exists()

    # With --telemetry-log, decision is logged and redacted.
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

    # Export logs via CLI.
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
