"""Shared pytest fixtures for WindUp Gate tests."""

import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

from windup_gate.data import Example

DEFAULT_LABELS = ("detect_language", "translate", "summarize", "code_help", "other")
SplitMutator = Callable[[str, list[dict[str, Any]]], None]
TextTransform = Callable[[str, Example], str]


@pytest.fixture
def write_splits(tmp_path: Path) -> Callable[..., Path]:
    def _write(
        directory: Path | None = None,
        *,
        change: SplitMutator | None = None,
        labels: Sequence[str] = DEFAULT_LABELS,
    ) -> Path:
        target = tmp_path if directory is None else directory
        target.mkdir(parents=True, exist_ok=True)
        for split in ("train", "validation", "test"):
            rows: list[dict[str, Any]] = [
                {
                    "id": f"{split}-{i}",
                    "text": f"{split} example {i}",
                    "label": label,
                    "group_id": f"{split}-group-{i}",
                    "source": "test-fixture",
                }
                for i, label in enumerate(labels)
            ]
            if change:
                change(split, rows)
            (target / f"{split}.jsonl").write_text(
                "\n".join(json.dumps(row) for row in rows), encoding="utf-8"
            )
        return target

    return _write


@pytest.fixture
def write_split_records(tmp_path: Path) -> Callable[..., Path]:
    def _write(
        splits: Mapping[str, Sequence[Example]],
        directory: Path | None = None,
        *,
        transform: TextTransform | None = None,
    ) -> Path:
        target = tmp_path if directory is None else directory
        target.mkdir(parents=True, exist_ok=True)
        for split in ("train", "validation", "test"):
            rows = [
                json.dumps(
                    {
                        "id": row.id,
                        "text": transform(split, row) if transform else row.text,
                        "label": row.label,
                        "group_id": row.group_id,
                        "source": row.source,
                    },
                    ensure_ascii=False,
                )
                for row in splits[split]
            ]
            (target / f"{split}.jsonl").write_text("\n".join(rows), encoding="utf-8")
        return target

    return _write
