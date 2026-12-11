"""WG-010 calibration experiment tests (TDD: RED first, then GREEN).

Fixtures are synthetic and local; production model weights and the frozen
final test split are never used here.
"""

import inspect
import json
import sys
from pathlib import Path

import pytest

EXP_DIR = Path(__file__).resolve().parents[1] / "experiments"
sys.path.insert(0, str(EXP_DIR))

from calibration_data import (  # noqa: E402
    CalibrationDataError,
    fingerprint_rows,
    load_calibration_data,
)
from calibration_metrics import (  # noqa: E402
    GRID_MARGINS,
    GRID_SCORES,
    brier_score,
    expected_calibration_error,
    select_thresholds,
)

LABELS = ("code_help", "detect_language", "other", "summarize", "translate")


def _row(label, idx, group, text=None):
    return {
        "id": f"t-{label}-{idx}",
        "text": text if text is not None else f"Proste polecenie {label} numer {idx} kot",
        "label": label,
        "group_id": group,
        "source": "synthetic-test",
    }


def _write_dataset(tmp_path, n_per_label_train=6, n_per_label_val=2):
    """Write a tiny train/validation dataset plus manifest into tmp_path."""
    train, val = [], []
    for label in LABELS:
        for i in range(n_per_label_train):
            train.append(_row(label, f"tr{i}", f"g-{label}-{i // 2}"))
        for i in range(n_per_label_val):
            val.append(_row(label, f"va{i}", f"gv-{label}-{i // 2}"))
    train.sort(key=lambda r: r["id"])
    val.sort(key=lambda r: r["id"])
    (tmp_path / "train.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in train) + "\n", encoding="utf-8"
    )
    (tmp_path / "validation.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in val) + "\n", encoding="utf-8"
    )
    from collections import Counter

    def counts(rows):
        c = Counter(r["label"] for r in rows)
        return {**{label: c[label] for label in LABELS}, "total": len(rows)}

    manifest = {
        "counts": {"train": counts(train), "validation": counts(val)},
        "groups": {
            "train": sorted({r["group_id"] for r in train}),
            "validation": sorted({r["group_id"] for r in val}),
        },
        "fingerprints": {
            "train": fingerprint_rows(train),
            "validation": fingerprint_rows(val),
        },
    }
    (tmp_path / "split-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
    )
    return tmp_path


def _rewrite_manifest(tmp_path):
    import hashlib

    manifest = {"counts": {}, "groups": {}, "fingerprints": {}}
    from collections import Counter

    for split in ("train", "validation"):
        rows = [
            json.loads(line)
            for line in (tmp_path / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        counter = Counter(r["label"] for r in rows)
        manifest["counts"][split] = {
            **{label: counter[label] for label in LABELS},
            "total": len(rows),
        }
        manifest["groups"][split] = sorted({r["group_id"] for r in rows})
        payload = [[r["id"], r["text"], r["label"], r["group_id"], r["source"]] for r in rows]
        manifest["fingerprints"][split] = hashlib.sha256(
            json.dumps(payload, ensure_ascii=False).encode("utf-8")
        ).hexdigest()
    (tmp_path / "split-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
    )


def test_loader_works_when_no_test_file(tmp_path):
    _write_dataset(tmp_path)
    assert not (tmp_path / "test.jsonl").exists()
    data = load_calibration_data(tmp_path)
    assert len(data["train"]) == 30
    assert len(data["validation"]) == 10


def test_loader_never_opens_test_file(tmp_path, monkeypatch):
    _write_dataset(tmp_path)
    import builtins

    real_open = builtins.open
    real_read_text = Path.read_text
    real_read_bytes = Path.read_bytes

    def guard_open(file, *args, **kwargs):
        if "test.jsonl" in str(file):
            raise AssertionError(f"experiment opened test file: {file}")
        return real_open(file, *args, **kwargs)

    def guard_read_text(self, *args, **kwargs):
        if "test.jsonl" in str(self):
            raise AssertionError(f"experiment read test file: {self}")
        return real_read_text(self, *args, **kwargs)

    def guard_read_bytes(self, *args, **kwargs):
        if "test.jsonl" in str(self):
            raise AssertionError(f"experiment read test file: {self}")
        return real_read_bytes(self, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", guard_open)
    monkeypatch.setattr(Path, "read_text", guard_read_text)
    monkeypatch.setattr(Path, "read_bytes", guard_read_bytes)
    import calibration as cal

    result = cal.run_experiment(tmp_path, tmp_path / "models", tmp_path / "reports")
    assert result["report"]["train"]["count"] == 30
    assert result["report"]["validation"]["count"] == 10


def test_fit_function_receives_no_validation(tmp_path):
    import calibration as cal

    assert "val" not in inspect.signature(cal.fit_models).parameters
    assert "validation" not in inspect.signature(cal.fit_models).parameters


def test_fit_sees_no_validation_canary(tmp_path):
    import calibration as cal

    _write_dataset(tmp_path)
    data = load_calibration_data(tmp_path)
    fitted = cal.fit_models(data["train"])
    canary = "xyzzycanarytoken"
    assert canary not in fitted["baseline"].named_steps["tfidf"].vocabulary_
    final_tfidf = fitted["calibrated"].calibrated_classifiers_[0].estimator.named_steps["tfidf"]
    assert canary not in final_tfidf.vocabulary_


def test_fold_train_vocab_excludes_heldout_only_token():
    import calibration as cal

    rows = []
    for label in LABELS:
        for i in range(6):
            token = "heldoutonlytoken" if (label == "other" and i >= 4) else "wspolny"
            rows.append(
                {
                    "id": f"f-{label}-{i}",
                    "text": f"{token} polecenie {label} {i}",
                    "label": label,
                    "group_id": f"fg-{label}-{i // 2}",
                    "source": "synthetic-test",
                }
            )
    texts = [r["text"] for r in rows]
    labels = [r["label"] for r in rows]
    groups = [r["group_id"] for r in rows]
    folds = cal.make_fold_indices(labels, groups)
    # Find a fold whose held-out part holds the special token rows.
    target = next((tr, te) for tr, te in folds if any("heldoutonlytoken" in texts[i] for i in te))
    tr, _ = target
    pipe = cal.make_pipeline()
    pipe.fit([texts[i] for i in tr], [labels[i] for i in tr])
    assert "heldoutonlytoken" not in pipe.named_steps["tfidf"].vocabulary_


def test_fold_indices_cover_each_row_once_with_disjoint_groups():
    import calibration as cal

    _rows = []
    for label in LABELS:
        for i in range(6):
            _rows.append((label, f"h-{label}-{i // 2}"))
    labels = [label for label, _ in _rows]
    groups = [group for _, group in _rows]
    folds = cal.make_fold_indices(labels, groups)
    assert len(folds) == 3
    seen = []
    for tr, te in folds:
        assert set(tr) & set(te) == set()
        assert set(groups[i] for i in tr) & set(groups[i] for i in te) == set()
        seen.extend(list(te))
    assert sorted(seen) == list(range(len(labels)))


@pytest.mark.parametrize(
    "breakage",
    [
        "duplicate_id",
        "unknown_label",
        "missing_field",
        "group_leak",
        "count_mismatch",
        "group_mismatch",
        "fingerprint_mismatch",
        "missing_label",
    ],
)
def test_loader_rejects_broken_datasets(tmp_path, breakage):
    _write_dataset(tmp_path)
    train_lines = (tmp_path / "train.jsonl").read_text(encoding="utf-8").splitlines()
    val_lines = (tmp_path / "validation.jsonl").read_text(encoding="utf-8").splitlines()
    manifest = json.loads((tmp_path / "split-manifest.json").read_text(encoding="utf-8"))
    if breakage == "duplicate_id":
        rec = json.loads(val_lines[0])
        rec["id"] = json.loads(train_lines[0])["id"]
        val_lines[0] = json.dumps(rec, ensure_ascii=False)
        (tmp_path / "validation.jsonl").write_text("\n".join(val_lines) + "\n", encoding="utf-8")
    elif breakage == "unknown_label":
        rec = json.loads(train_lines[0])
        rec["label"] = "nieznana"
        train_lines[0] = json.dumps(rec, ensure_ascii=False)
        (tmp_path / "train.jsonl").write_text("\n".join(train_lines) + "\n", encoding="utf-8")
    elif breakage == "missing_field":
        rec = json.loads(train_lines[0])
        del rec["group_id"]
        train_lines[0] = json.dumps(rec, ensure_ascii=False)
        (tmp_path / "train.jsonl").write_text("\n".join(train_lines) + "\n", encoding="utf-8")
    elif breakage == "group_leak":
        rec = json.loads(val_lines[0])
        rec["group_id"] = json.loads(train_lines[0])["group_id"]
        val_lines[0] = json.dumps(rec, ensure_ascii=False)
        (tmp_path / "validation.jsonl").write_text("\n".join(val_lines) + "\n", encoding="utf-8")
    elif breakage == "count_mismatch":
        manifest["counts"]["train"]["code_help"] += 1
        (tmp_path / "split-manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
        )
    elif breakage == "group_mismatch":
        manifest["groups"]["train"] = ["nieistniejaca-grupa"]
        (tmp_path / "split-manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
        )
    elif breakage == "fingerprint_mismatch":
        manifest["fingerprints"]["train"] = "0" * 64
        (tmp_path / "split-manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
        )
    elif breakage == "missing_label":
        train_lines = [line for line in train_lines if json.loads(line)["label"] != "other"]
        (tmp_path / "train.jsonl").write_text("\n".join(train_lines) + "\n", encoding="utf-8")
    with pytest.raises(CalibrationDataError):
        load_calibration_data(tmp_path)


def test_modified_validation_does_not_change_fitted_probs(tmp_path):
    import calibration as cal

    _write_dataset(tmp_path)
    data = load_calibration_data(tmp_path)
    fitted = cal.fit_models(data["train"])
    probe = ["Proste polecenie translate numer 0 kot", "Proste polecenie other numer 1 kot"]
    before_base = cal.predict_probas_baseline(fitted["baseline"], probe)[0].tolist()
    before_cal = cal.predict_probas_calibrated(fitted["calibrated"], probe)[0].tolist()
    # Rewrite validation with different texts and reload; fitted model is untouched.
    val_lines = (tmp_path / "validation.jsonl").read_text(encoding="utf-8").splitlines()
    changed = []
    for line in val_lines:
        rec = json.loads(line)
        rec["text"] = "Zupelnie inny tekst walidacyjny " + rec["id"]
        changed.append(json.dumps(rec, ensure_ascii=False))
    (tmp_path / "validation.jsonl").write_text("\n".join(changed) + "\n", encoding="utf-8")
    _rewrite_manifest(tmp_path)
    after_base = cal.predict_probas_baseline(fitted["baseline"], probe)[0].tolist()
    after_cal = cal.predict_probas_calibrated(fitted["calibrated"], probe)[0].tolist()
    assert before_base == after_base
    assert before_cal == after_cal


def test_classes_order_alignment(tmp_path):
    import calibration as cal

    _write_dataset(tmp_path)
    data = load_calibration_data(tmp_path)
    fitted = cal.fit_models(data["train"])
    probas, classes = cal.predict_probas_calibrated(
        fitted["calibrated"], [r.text for r in data["validation"][:3]]
    )
    assert list(classes) == list(fitted["calibrated"].classes_)
    assert set(classes) == set(LABELS)
    base_probas, base_classes = cal.predict_probas_baseline(
        fitted["baseline"], [r.text for r in data["validation"][:3]]
    )
    assert set(base_classes) == set(LABELS)
    assert probas.shape[1] == len(LABELS)
    assert base_probas.shape[1] == len(LABELS)


def test_calibrated_predict_uses_outer_predict_proba(tmp_path, monkeypatch):
    import calibration as cal

    _write_dataset(tmp_path)
    data = load_calibration_data(tmp_path)
    fitted = cal.fit_models(data["train"])
    calls = {"outer": 0, "inner": 0}
    outer = fitted["calibrated"].predict_proba
    inner = fitted["calibrated"].calibrated_classifiers_[0].estimator.predict_proba

    def spy_outer(X):
        calls["outer"] += 1
        return outer(X)

    def spy_inner(X):
        calls["inner"] += 1
        return inner(X)

    monkeypatch.setattr(fitted["calibrated"], "predict_proba", spy_outer)
    monkeypatch.setattr(
        fitted["calibrated"].calibrated_classifiers_[0].estimator, "predict_proba", spy_inner
    )
    cal.predict_probas_calibrated(fitted["calibrated"], ["jakis tekst testowy kot"])
    assert calls["outer"] == 1
    assert calls["inner"] == 0


def test_brier_hand_calculation():
    # Two rows, two classes: mean of sum_c (p - onehot)^2, no /classes, no /2.
    probas = [[0.7, 0.2, 0.1, 0.0, 0.0], [0.1, 0.1, 0.1, 0.1, 0.6]]
    got = brier_score(probas, [0, 4])
    row0 = (0.7 - 1) ** 2 + 0.2**2 + 0.1**2
    row1 = 0.1**2 + 0.1**2 + 0.1**2 + 0.1**2 + (0.6 - 1) ** 2
    assert got == pytest.approx((row0 + row1) / 2)


def test_ece_hand_calculation():
    # 4 rows: max probs 0.9 (correct), 0.8 (wrong), 0.6 (correct), 0.4 (wrong).
    # Bins 10 equal widths, last includes 1.0; empty bins omitted.
    out = expected_calibration_error([0.9, 0.8, 0.6, 0.4], [True, False, True, False])
    assert out["total"] == 4
    assert out["ece"] == pytest.approx(
        (abs(1.0 - 0.9) + abs(0.0 - 0.8) + abs(1.0 - 0.6) + abs(0.0 - 0.4)) / 4
    )
    assert sum(b["count"] for b in out["bins"]) == 4


def test_zero_accepted_gives_null_accuracy_and_infeasible():
    grid = [
        {
            "min_score": 0.0,
            "min_margin": 0.0,
            "accepted_count": 0,
            "accepted_correct": 0,
            "accepted_accuracy": None,
            "coverage": 0.0,
        },
    ]
    out = select_thresholds(grid, total=10)
    assert out["status"] == "infeasible"
    assert out["selected_thresholds"] is None


def test_infeasible_selection_returns_null_not_closest():
    grid = [
        {
            "min_score": s,
            "min_margin": 0.15,
            "accepted_count": 20,
            "accepted_correct": 17,
            "accepted_accuracy": 17 / 20,
            "coverage": 0.4,
        }
        for s in (0.0, 0.5)
    ]
    out = select_thresholds(grid, total=50)
    assert out["status"] == "infeasible"
    assert out["selected_thresholds"] is None


def test_threshold_grid_shape_and_default_present():
    assert len(GRID_SCORES) == 21
    assert len(GRID_MARGINS) == 21
    assert len(GRID_SCORES) * len(GRID_MARGINS) == 441
    assert 0.6 in GRID_SCORES
    assert 0.15 in GRID_MARGINS


def test_selection_prefers_coverage_then_accuracy_then_higher_thresholds():
    grid = [
        {
            "min_score": 0.5,
            "min_margin": 0.1,
            "accepted_count": 20,
            "accepted_correct": 19,
            "accepted_accuracy": 0.95,
            "coverage": 0.4,
        },
        {
            "min_score": 0.6,
            "min_margin": 0.1,
            "accepted_count": 20,
            "accepted_correct": 20,
            "accepted_accuracy": 1.0,
            "coverage": 0.4,
        },
        {
            "min_score": 0.7,
            "min_margin": 0.2,
            "accepted_count": 25,
            "accepted_correct": 24,
            "accepted_accuracy": 0.96,
            "coverage": 0.5,
        },
    ]
    out = select_thresholds(grid, total=50)
    assert out["status"] == "feasible"
    assert out["selected_thresholds"] == {"min_score": 0.7, "min_margin": 0.2}


def test_roundtrip_same_probs_and_no_overwrite(tmp_path):
    import calibration as cal

    _write_dataset(tmp_path)
    result = cal.run_experiment(tmp_path, tmp_path / "models", tmp_path / "reports")
    for name in ("baseline", "calibrated"):
        path = result["run_dir"] / f"{name}.joblib"
        assert path.exists()
        reloaded = cal.load_artifact(path)
        probe = ["Proste polecenie code_help numer 0 kot"]
        if name == "baseline":
            p1 = cal.predict_probas_baseline(result["fitted"][name], probe)[0].tolist()
            p2 = cal.predict_probas_baseline(reloaded, probe)[0].tolist()
        else:
            p1 = cal.predict_probas_calibrated(result["fitted"][name], probe)[0].tolist()
            p2 = cal.predict_probas_calibrated(reloaded, probe)[0].tolist()
        assert p1 == p2
    with pytest.raises(FileExistsError):
        cal.run_experiment(
            tmp_path, tmp_path / "models", tmp_path / "reports2", run_id=result["run_id"]
        )
    # Same run id under same root must fail without overwriting.
    with pytest.raises(FileExistsError):
        cal.save_artifact(result["fitted"]["baseline"], result["run_dir"] / "baseline.joblib")
