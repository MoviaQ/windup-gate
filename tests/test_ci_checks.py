import importlib.util
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load_ci_checks() -> Any:
    path = ROOT / "scripts" / "ci_checks.py"
    spec = importlib.util.spec_from_file_location("ci_checks_under_test", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    return module


def test_verify_datasets_passes_on_repository_data():
    ci_checks = _load_ci_checks()
    summary = ci_checks.verify_datasets(ROOT)
    assert summary["data/demo"] == {"train": 60, "validation": 20, "test": 20}
    assert summary["data/curated"] == {"train": 150, "validation": 50, "test": 50}


def test_verify_datasets_detects_modified_frozen_file(tmp_path: Path):
    ci_checks = _load_ci_checks()
    shutil.copytree(ROOT / "data" / "demo", tmp_path / "data" / "demo")
    shutil.copytree(ROOT / "data" / "curated", tmp_path / "data" / "curated")

    target = tmp_path / "data" / "curated" / "validation.jsonl"
    target.write_text(target.read_text(encoding="utf-8") + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        ci_checks.verify_datasets(tmp_path)


def test_check_regression_thresholds_rejects_test_split_and_regressions():
    ci_checks = _load_ci_checks()
    good = {
        "split": "validation",
        "macro_f1": ci_checks.MIN_CURATED_MACRO_F1,
        "coverage": ci_checks.MIN_CURATED_COVERAGE,
        "accepted_accuracy": ci_checks.MIN_CURATED_ACCEPTED_ACCURACY,
    }
    assert ci_checks.check_regression_thresholds(good) == {
        "macro_f1": ci_checks.MIN_CURATED_MACRO_F1,
        "coverage": ci_checks.MIN_CURATED_COVERAGE,
        "accepted_accuracy": ci_checks.MIN_CURATED_ACCEPTED_ACCURACY,
    }

    with pytest.raises(ValueError, match="split='validation'"):
        ci_checks.check_regression_thresholds({**good, "split": "test"})

    with pytest.raises(ValueError, match="macro_f1="):
        ci_checks.check_regression_thresholds({**good, "macro_f1": 0.50})

    with pytest.raises(ValueError, match="accepted_accuracy=None"):
        ci_checks.check_regression_thresholds({**good, "accepted_accuracy": None})


@pytest.mark.parametrize(
    "value",
    [float("nan"), float("inf"), float("-inf"), True, None, "0.9", 10**400],
)
@pytest.mark.parametrize("field", ["macro_f1", "coverage", "accepted_accuracy"])
def test_check_regression_thresholds_rejects_nonfinite_or_non_numeric_metrics(field, value):
    ci_checks = _load_ci_checks()
    good = {
        "split": "validation",
        "macro_f1": ci_checks.MIN_CURATED_MACRO_F1,
        "coverage": ci_checks.MIN_CURATED_COVERAGE,
        "accepted_accuracy": ci_checks.MIN_CURATED_ACCEPTED_ACCURACY,
    }
    with pytest.raises(ValueError, match=field):
        ci_checks.check_regression_thresholds({**good, field: value})


def test_run_regression_gate_passes_on_curated_validation():
    ci_checks = _load_ci_checks()
    metrics = ci_checks.run_regression_gate(ROOT / "data" / "curated")
    assert metrics["macro_f1"] >= ci_checks.MIN_CURATED_MACRO_F1
    assert metrics["coverage"] >= ci_checks.MIN_CURATED_COVERAGE
    assert metrics["accepted_accuracy"] >= ci_checks.MIN_CURATED_ACCEPTED_ACCURACY
