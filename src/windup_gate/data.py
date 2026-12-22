"""Read fixed JSONL splits and reject obvious data leakage before learning."""

import hashlib
import json
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from windup_gate.text import normalized_text

SPLITS = ("train", "validation", "test")
EXAMPLE_FIELDS = ("id", "text", "label", "group_id", "source")
METADATA_FIELDS = tuple(field for field in EXAMPLE_FIELDS if field != "text")


class DatasetError(ValueError):
    """The dataset is missing, invalid, or leaks between splits."""


@dataclass(frozen=True)
class Example:
    id: str
    text: str
    label: str
    group_id: str
    source: str


def _normalize_allowed_labels(allowed_labels: Collection[str]) -> set[str]:
    if isinstance(allowed_labels, (str, bytes)):
        raise DatasetError("allowed_labels must be a collection of label strings, not a string")
    if any(not isinstance(label, str) or not label.strip() for label in allowed_labels):
        raise DatasetError("allowed_labels must contain nonempty strings")
    labels = set(allowed_labels)
    if len(labels) < 2:
        raise DatasetError("allowed_labels must contain at least two distinct labels")
    return labels


def parse_declared_labels(metadata: Mapping[str, Any]) -> set[str] | None:
    """Validate optional ``metadata['labels']`` shared across classifier artifacts."""
    if "labels" not in metadata:
        return None
    raw = metadata["labels"]
    if (
        not isinstance(raw, (list, tuple))
        or len(raw) < 2
        or any(not isinstance(item, str) or not item.strip() for item in raw)
    ):
        raise ValueError("Artifact metadata 'labels' must be a list of at least two strings")
    labels = set(raw)
    if len(labels) != len(raw):
        raise ValueError("Artifact metadata 'labels' must not contain duplicates")
    return labels


def load_splits(
    directory: Path, *, allowed_labels: Collection[str] | None = None
) -> dict[str, list[Example]]:
    directory = Path(directory)
    expected_labels = (
        _normalize_allowed_labels(allowed_labels) if allowed_labels is not None else None
    )
    result: dict[str, list[Example]] = {}
    seen_ids: set[str] = set()
    seen_texts: set[str] = set()
    group_splits: dict[str, str] = {}
    for split in SPLITS:
        path = directory / f"{split}.jsonl"
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError) as exc:
            raise DatasetError(f"Cannot read {path}: {exc}") from exc
        rows: list[Example] = []
        for number, line in enumerate(lines, start=1):
            if not line.strip():
                continue
            location = f"{path}:{number}"
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise DatasetError(f"Invalid JSON at {location}") from exc
            if not isinstance(record, dict) or any(
                not isinstance(record.get(key), str) or not record[key].strip()
                for key in EXAMPLE_FIELDS
            ):
                raise DatasetError(
                    f"Expected nonempty string fields {EXAMPLE_FIELDS} at {location}"
                )
            for key in METADATA_FIELDS:
                if record[key] != record[key].strip():
                    raise DatasetError(
                        f"Field {key!r} must not have leading or trailing whitespace at {location}"
                    )
            row = Example(**{key: record[key] for key in EXAMPLE_FIELDS})
            if expected_labels is not None and row.label not in expected_labels:
                raise DatasetError(f"Unknown label {row.label!r} at {location}")
            text_key = normalized_text(row.text)
            if row.id in seen_ids or text_key in seen_texts:
                raise DatasetError(f"Duplicate ID or text at {location}")
            if row.group_id in group_splits and group_splits[row.group_id] != split:
                raise DatasetError(f"Group {row.group_id!r} leaks between splits at {location}")
            seen_ids.add(row.id)
            seen_texts.add(text_key)
            group_splits[row.group_id] = split
            rows.append(row)
        split_label_set = {row.label for row in rows}
        if expected_labels is None:
            if len(split_label_set) < 2:
                raise DatasetError(f"{path} must contain at least two distinct labels")
            expected_labels = split_label_set
        elif split_label_set != expected_labels:
            raise DatasetError(f"{path} must contain all labels: {tuple(sorted(expected_labels))}")
        result[split] = rows
    return result


def split_labels(splits: Mapping[str, Sequence[Example]]) -> tuple[str, ...]:
    """Return sorted distinct labels defined by the train split."""
    return tuple(sorted({row.label for row in splits["train"]}))


def fingerprint(rows: Sequence[Example]) -> str:
    """Hash exactly the ordered examples consumed by training."""
    payload = [[row.id, row.text, row.label, row.group_id, row.source] for row in rows]
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False).encode("utf-8")).hexdigest()
