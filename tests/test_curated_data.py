"""Kontrola zamrożonego zbioru curated (WG-016): liczebności, grupy, fingerprinty.

Test strukturalny: nie ocenia modelu, nie trenuje, nie używa treści podziału
`test` do niczego poza kontrolą liczby rekordów i grup przez `load_splits()`.
Zamrożenie v1 pilnują twarde stałe (hash manifestu i fingerprinty): przypadek
wspólna edycja danych albo manifestu zmienia któryś z tych hashy i test pada.
"""

import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from windup_gate.data import fingerprint, load_splits
from windup_gate.types import LABELS

CURATED_DIR = Path("data/curated")
MANIFEST_PATH = CURATED_DIR / "split-manifest.json"

# Zamrożony v1 — ślądy do porównania bez czytania manifestu w czasie testu.
# Manifest z 2026-10-10: sha256 pliku split-manifest.json.
EXPECTED_MANIFEST_SHA256 = "d2a1eaba5e674d4adecdf2c877be4e220588552365617e17ae18072ced8f78f2"
# Fingerprinty wyliczone funkją `fingerprint` src/windup_gate/data.py
# i wpisane z założenia w docs/dataset-card.md.
EXPECTED_FINGERPRINTS = {
    "train": "1eeb5657d43e5b2dad0aa8efe97187f0c93483cda71339ff90bc6d9152baf2a7",
    "validation": "7e19e7c227af6f886f3d56c01e9adbc280699be355657f270ef501302826823b",
    "test": "1ac79fe81b31c6a2f7d54f973d56fd40a8f8b2f0bea3d1bafe7d2a8e444592b3",
}
# Niezależne oczekiwanie z karty zadań: 250 rekordów, po 50 na klasę,
# train 150, validation 50, test 50, 50 grup po 5 wariantów.
EXPECTED_TOTAL = 250
EXPECTED_PER_CLASS = 50
EXPECTED_SPLIT_TOTALS = {"train": 150, "validation": 50, "test": 50}
EXPECTED_VARIANTS_PER_GROUP = 5
EXPECTED_VERSION = "synthetic-curated-v1"
EXPECTED_SEED = 42


def manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def group_ids_for_label(label: str) -> list[str]:
    return sorted(f"cur-{label}-{number:02d}" for number in range(10))


def reproduce_group_assignment() -> dict[str, str]:
    """Odtwarza podział z manifestu: Random(42) po LABELS, 6/2/2 grup na klasę."""
    rng = random.Random(EXPECTED_SEED)
    assignment: dict[str, str] = {}
    for label in LABELS:  # kolejność: code_help, detect_language, other, summarize, translate
        ids = group_ids_for_label(label)
        rng.shuffle(ids)
        for split, part in zip(
            ("train", "validation", "test"),
            (ids[:6], ids[6:8], ids[8:10]),
            strict=True,
        ):
            assignment.update({group: split for group in part})
    return assignment


def test_whole_frozen_manifest_bytes() -> None:
    sha = hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest()
    assert sha == EXPECTED_MANIFEST_SHA256


def test_manifest_header_fields() -> None:
    manifest_data = manifest()
    assert manifest_data["version"] == EXPECTED_VERSION
    assert manifest_data["seed"] == EXPECTED_SEED
    assert manifest_data["total_records"] == EXPECTED_TOTAL
    assert manifest_data["variants_per_group"] == EXPECTED_VARIANTS_PER_GROUP
    assert manifest_data["source_value"] == "synthetic-muse-opencode-v1"


def test_counts_per_split_and_class() -> None:
    manifest_counts = manifest()["counts"]
    assert set(manifest_counts) == set(EXPECTED_SPLIT_TOTALS)
    splits = load_splits(CURATED_DIR.resolve())
    for split, expected_total in EXPECTED_SPLIT_TOTALS.items():
        rows = splits[split]
        assert len(rows) == expected_total
        per_class = Counter(row.label for row in rows)
        assert set(per_class) == set(LABELS)
        for label in LABELS:
            expected_count = expected_total // len(LABELS)
            assert per_class[label] == expected_count
            assert manifest_counts[split][label] == expected_count, (
                f"manifest disagrees with data for {split}/{label}"
            )


def test_group_families_shape_and_ownership() -> None:
    splits = load_splits(CURATED_DIR.resolve())
    seen_groups: dict[str, Counter] = {}
    for split in ("train", "validation", "test"):
        for row in splits[split]:
            variants = seen_groups.setdefault(row.group_id, Counter())
            variants[row.label] += 1
            # id rodziny koduje etykietę zgodnie z taksonomią: cur-<etykieta>-<NN>
            family_label = row.group_id[len("cur-") : row.group_id.rfind("-")]
            assert family_label == row.label, f"{row.id}: {family_label} != {row.label}"
            assert row.id.startswith(row.group_id)
    assert len(seen_groups) == EXPECTED_TOTAL // EXPECTED_VARIANTS_PER_GROUP == 50
    for group, labels in seen_groups.items():
        assert sum(labels.values()) == EXPECTED_VARIANTS_PER_GROUP, group
        assert set(labels) == {next(iter(labels))}, group


def test_split_reproduction_random42_matches_manifest() -> None:
    manifest_groups: dict[str, list[str]] = manifest()["groups"]
    assert set(manifest_groups) == {"train", "validation", "test"}
    reproduced = reproduce_group_assignment()
    for split, groups in manifest_groups.items():
        assert groups == sorted(groups)
        for group in groups:
            assert reproduced[group] == split, f"{group}: expected {split}"
    assert set(reproduced) == {group for groups in manifest_groups.values() for group in groups}


def test_dataset_fingerprints_match_manifest_and_frozen_v1() -> None:
    manifest_fingerprints = manifest()["fingerprints"]
    assert manifest_fingerprints == EXPECTED_FINGERPRINTS
    splits = load_splits(CURATED_DIR.resolve())
    for split, expected in EXPECTED_FINGERPRINTS.items():
        assert fingerprint(splits[split]) == expected, f"{split} changed"


def test_files_sorted_by_id_and_cross_split_disjoint() -> None:
    splits = load_splits(CURATED_DIR.resolve())
    train_groups = {row.group_id for row in splits["train"]}
    validation_groups = {row.group_id for row in splits["validation"]}
    test_groups = {row.group_id for row in splits["test"]}
    assert not (
        train_groups & validation_groups
        or train_groups & test_groups
        or validation_groups & test_groups
    )
    for split, rows in splits.items():
        ids = [row.id for row in rows]
        assert ids == sorted(ids), split


def test_no_paraphrase_duplicates_between_train_and_validation() -> None:
    # load_splits() już odrzuca duplikaty globalnie; tu polegamy na niezależnym
    # porównaniu tekstów znormalizowanych między train i validation.
    from windup_gate.data import normalized_text

    train_texts = {normalized_text(row.text) for row in load_splits(CURATED_DIR.resolve())["train"]}
    for row in load_splits(CURATED_DIR.resolve())["validation"]:
        assert normalized_text(row.text) not in train_texts, row.id
