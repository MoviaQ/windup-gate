"""Tests for benchmark shared helpers and curated dataset build protection."""

import importlib.util
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_benchmark_common_percentile_and_memory():
    common = _load_module("benchmarks_common", ROOT / "benchmarks" / "_common.py")
    values = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0]
    assert common.percentile(list(reversed(values)), 0) == 10.0
    assert common.percentile(values, 50) == 50.0
    assert common.percentile(values, 95) == 100.0
    assert common.percentile(values, 100) == 100.0
    assert common.memory_mb() > 0

    with pytest.raises(ValueError):
        common.percentile([], 50)
    with pytest.raises(ValueError):
        common.percentile(values, -1)
    with pytest.raises(ValueError):
        common.percentile(values, 101)
    with pytest.raises(ValueError):
        common.percentile(values, math.nan)


def test_curated_build_refuses_overwrite_without_force_and_matches_frozen_manifest(tmp_path):
    build = _load_module("curated_build", ROOT / "data" / "curated" / "build.py")
    frozen = json.loads((ROOT / "data" / "curated" / "manifest.json").read_text(encoding="utf-8"))
    assert tuple(frozen["labels"]) == build.CURATED_V1_LABELS
    assert not hasattr(build, "LABELS")

    manifest = build.build_dataset(tmp_path)
    assert manifest["file_sha256"] == frozen["file_sha256"]
    assert manifest["fingerprints"] == frozen["fingerprints"]

    with pytest.raises(FileExistsError, match="--force"):
        build.build_dataset(tmp_path)

    assert build.main(["--output", str(tmp_path)]) == 2
    assert build.main(["--output", str(tmp_path), "--force"]) == 0


def test_curated_build_cli_protects_existing_directory(tmp_path):
    build_script = str(ROOT / "data" / "curated" / "build.py")
    first = subprocess.run(
        [sys.executable, build_script, "--output", str(tmp_path)],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert first.returncode == 0, first.stderr

    second = subprocess.run(
        [sys.executable, build_script, "--output", str(tmp_path)],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert second.returncode == 2
    assert "--force" in second.stderr
