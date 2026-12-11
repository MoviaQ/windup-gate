"""Local loader for the WG-010 calibration experiment.

Reads only train/validation splits plus the split manifest. The frozen final
test split is never opened here, not even for validation.
"""

import hashlib
import json
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import joblib

from windup_gate.types import LABELS

SCHEMA = "wg010-calibration-experiment-v1"
SPLITS = ("train", "validation")


class CalibrationDataError(ValueError):
    """Calibration input is missing, invalid, or inconsistent with manifest."""


@dataclass(frozen=True)
class CalibrationRow:
    id: str
    text: str
    label: str
    group_id: str
    source: str


def normalize_text(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def fingerprint_rows(rows) -> str:
    items = [
        [r["id"], r["text"], r["label"], r["group_id"], r["source"]]
        if isinstance(r, dict)
        else [r.id, r.text, r.label, r.group_id, r.source]
        for r in rows
    ]
    return hashlib.sha256(json.dumps(items, ensure_ascii=False).encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_artifact(obj: dict, path: Path) -> None:
    """Exclusive artifact write; refuses to overwrite existing files."""
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite artifact: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "xb") as handle:
        joblib.dump(obj, handle)


def load_artifact(path: Path):
    """Trust-local roundtrip load; rejects foreign (e.g. production) schemas."""
    artifact = joblib.load(path)
    if not isinstance(artifact, dict) or artifact.get("schema_version") != SCHEMA:
        raise ValueError(f"Unsupported calibration artifact schema in {path}")
    return artifact["model"]


def _read_jsonl(path: Path) -> list[dict]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        raise CalibrationDataError(f"Cannot read {path}: {exc}") from exc
    records = []
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise CalibrationDataError(f"Invalid JSON at {path}:{number}") from exc
        records.append(record)
    return records


def _to_row(record: dict, location: str) -> CalibrationRow:
    fields = ("id", "text", "label", "group_id", "source")
    if not isinstance(record, dict) or any(
        not isinstance(record.get(key), str) or not record[key].strip() for key in fields
    ):
        raise CalibrationDataError(f"Expected nonempty string fields {fields} at {location}")
    row = CalibrationRow(**{key: record[key] for key in fields})
    if row.label not in LABELS:
        raise CalibrationDataError(f"Unknown label {row.label!r} at {location}")
    return row


def load_calibration_data(directory: Path) -> dict[str, list[CalibrationRow]]:
    """Load train/validation rows and cross-check them against the manifest."""
    directory = Path(directory)
    try:
        manifest = json.loads((directory / "split-manifest.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CalibrationDataError(f"Cannot read manifest: {exc}") from exc
    result: dict[str, list[CalibrationRow]] = {}
    seen_ids: set[str] = set()
    seen_texts: set[str] = set()
    group_splits: dict[str, str] = {}
    for split in SPLITS:
        records = _read_jsonl(directory / f"{split}.jsonl")
        rows: list[CalibrationRow] = []
        for index, record in enumerate(records, start=1):
            row = _to_row(record, f"{split}.jsonl:{index}")
            text_key = normalize_text(row.text)
            if row.id in seen_ids or text_key in seen_texts:
                raise CalibrationDataError(f"Duplicate ID or text at {split}.jsonl:{index}")
            if row.group_id in group_splits and group_splits[row.group_id] != split:
                raise CalibrationDataError(
                    f"Group {row.group_id!r} leaks between splits at {split}.jsonl:{index}"
                )
            seen_ids.add(row.id)
            seen_texts.add(text_key)
            group_splits[row.group_id] = split
            rows.append(row)
        if {row.label for row in rows} != set(LABELS):
            raise CalibrationDataError(f"{split}.jsonl must contain all labels: {LABELS}")
        result[split] = rows
    _check_manifest(directory, manifest, result)
    return result


def _check_manifest(directory: Path, manifest: dict, result: dict) -> None:
    try:
        counts = manifest["counts"]
        groups = manifest["groups"]
        fingerprints = manifest["fingerprints"]
    except (KeyError, TypeError) as exc:
        raise CalibrationDataError(f"Manifest misses required keys: {exc}") from exc
    for split, rows in result.items():
        per_class: dict[str, int] = {label: 0 for label in LABELS}
        for row in rows:
            per_class[row.label] += 1
        expected_counts = counts.get(split, {})
        for label in LABELS:
            if expected_counts.get(label) != per_class[label]:
                raise CalibrationDataError(f"Manifest count mismatch for {split}/{label}")
        if expected_counts.get("total") != len(rows):
            raise CalibrationDataError(f"Manifest total mismatch for {split}")
        if sorted(groups.get(split, [])) != sorted({row.group_id for row in rows}):
            raise CalibrationDataError(f"Manifest group mismatch for {split}")
        if fingerprints.get(split) != fingerprint_rows(rows):
            raise CalibrationDataError(f"Manifest fingerprint mismatch for {split}")
