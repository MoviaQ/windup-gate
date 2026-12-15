import pytest

from windup_gate.data import DatasetError, load_splits


def test_load_splits_preserves_labels_and_provenance(write_splits):
    splits = load_splits(write_splits())
    assert len(splits["train"]) == 5
    assert splits["test"][0].source == "test-fixture"


@pytest.mark.parametrize(
    "field,value",
    [
        ("id", "train-0"),
        ("group_id", "train-group-0"),
        ("text", "  TRAIN   example 0  "),
    ],
)
def test_rejects_leakage_between_splits(write_splits, field, value):
    def change(split, rows):
        if split == "test":
            rows[0][field] = value

    with pytest.raises(DatasetError):
        load_splits(write_splits(change=change))


@pytest.mark.parametrize(
    "field,value", [("label", "invented"), ("text", ""), ("group_id", 7), ("source", None)]
)
def test_rejects_invalid_records(write_splits, field, value):
    def change(split, rows):
        rows[0][field] = value

    with pytest.raises(DatasetError):
        load_splits(write_splits(change=change))


def test_rejects_missing_or_malformed_data(tmp_path, write_splits):
    with pytest.raises(DatasetError):
        load_splits(tmp_path)
    write_splits(tmp_path)
    (tmp_path / "test.jsonl").write_text("not json", encoding="utf-8")
    with pytest.raises(DatasetError, match="test.jsonl"):
        load_splits(tmp_path)


def test_requires_all_classes_in_each_split(write_splits):
    with pytest.raises(DatasetError):
        load_splits(write_splits(change=lambda split, rows: rows.pop()))
