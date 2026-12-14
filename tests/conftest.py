"""Shared pytest fixtures for WindUp Gate tests."""

import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol

import pytest

from windup_gate.data import Example
from windup_gate.types import LABELS

SPLITS = ("train", "validation", "test")
SplitMutator = Callable[[str, list[dict[str, Any]]], None]
TextTransform = Callable[[str, Example], str]


class SplitWriter(Protocol):
    def __call__(
        self,
        directory: Path | None = None,
        *,
        change: SplitMutator | None = None,
        labels: Sequence[str] = LABELS,
    ) -> Path: ...


class SplitRecordWriter(Protocol):
    def __call__(
        self,
        splits: Mapping[str, Sequence[Example]],
        directory: Path | None = None,
        *,
        transform: TextTransform | None = None,
    ) -> Path: ...


def _write_split_files(target: Path, rows_by_split: Mapping[str, Sequence[dict[str, Any]]]) -> Path:
    target.mkdir(parents=True, exist_ok=True)
    for split in SPLITS:
        lines = [json.dumps(row, ensure_ascii=False) for row in rows_by_split[split]]
        (target / f"{split}.jsonl").write_text("\n".join(lines), encoding="utf-8")
    return target


@pytest.fixture
def write_splits(tmp_path: Path) -> SplitWriter:
    def _write(
        directory: Path | None = None,
        *,
        change: SplitMutator | None = None,
        labels: Sequence[str] = LABELS,
    ) -> Path:
        rows_by_split: dict[str, list[dict[str, Any]]] = {}
        for split in SPLITS:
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
            rows_by_split[split] = rows
        return _write_split_files(tmp_path if directory is None else directory, rows_by_split)

    return _write


@pytest.fixture
def write_split_records(tmp_path: Path) -> SplitRecordWriter:
    def _write(
        splits: Mapping[str, Sequence[Example]],
        directory: Path | None = None,
        *,
        transform: TextTransform | None = None,
    ) -> Path:
        rows_by_split = {
            split: [
                {
                    "id": row.id,
                    "text": transform(split, row) if transform else row.text,
                    "label": row.label,
                    "group_id": row.group_id,
                    "source": row.source,
                }
                for row in splits[split]
            ]
            for split in SPLITS
        }
        return _write_split_files(tmp_path if directory is None else directory, rows_by_split)

    return _write
