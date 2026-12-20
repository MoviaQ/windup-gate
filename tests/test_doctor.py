"""Tests for read-only diagnostics (`windup-gate doctor`)."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from importlib.machinery import ModuleSpec
from pathlib import Path

import pytest

from windup_gate.doctor import run_doctor
from windup_gate.training import train

DATA = Path(__file__).resolve().parents[1] / "data" / "demo"
ROOT = Path(__file__).resolve().parents[1]


def _write_config(path: Path, model: Path, extra: str = "") -> Path:
    path.write_text(
        f'[router]\nmodel = "{model.as_posix()}"\n{extra}',
        encoding="utf-8",
    )
    return path


def _by_name(report: dict) -> dict[str, dict]:
    return {check["name"]: check for check in report["checks"]}


@pytest.fixture
def model(tmp_path: Path) -> Path:
    path = tmp_path / "intent.joblib"
    train(DATA, path)
    return path


def test_doctor_valid_config_reports_ok(tmp_path, model, monkeypatch):
    monkeypatch.chdir(tmp_path)
    private = tmp_path / "data" / "private"
    private.mkdir(parents=True)
    private.chmod(0o700)
    cfg = _write_config(tmp_path / "gate.toml", model)

    report = run_doctor(cfg)

    assert report["ok"] is True
    checks = _by_name(report)
    assert {
        "python",
        "package:torch",
        "package:ftfy",
        "package:sentence_transformers",
        "config",
        "router_model",
        "private_data",
        "unix_socket_path",
    } <= set(checks)
    for check in report["checks"]:
        assert set(check) == {"name", "status", "detail"}
        assert check["status"] in {"ok", "warn", "error"}
        assert check["detail"]
    assert checks["python"]["status"] == "ok"
    assert "Python" in checks["python"]["detail"]
    assert checks["config"]["status"] == "ok"
    assert checks["router_model"]["status"] == "ok"
    assert checks["private_data"]["status"] == "ok"
    assert checks["unix_socket_path"]["status"] == "ok"


def test_doctor_missing_router_model_and_weights_are_errors(tmp_path, model):
    missing_model = tmp_path / "absent.joblib"
    cfg = _write_config(
        tmp_path / "gate.toml",
        missing_model,
        "\n[specialists.detect_language]\n"
        'kind = "windup_language"\n'
        f'model = "{(tmp_path / "absent.pt").as_posix()}"\n',
    )

    report = run_doctor(cfg, private_dir=tmp_path / "no-private")

    assert report["ok"] is False
    checks = _by_name(report)
    assert checks["router_model"]["status"] == "error"
    assert "not found" in checks["router_model"]["detail"]
    assert checks["specialist:detect_language"]["status"] == "error"
    assert "not found" in checks["specialist:detect_language"]["detail"]
    assert checks["private_data"]["status"] == "ok"

    weights = tmp_path / "model.pt"
    weights.write_bytes(b"trusted local placeholder")
    cfg_ok = _write_config(
        tmp_path / "gate-ok.toml",
        model,
        "\n[specialists.detect_language]\n"
        'kind = "windup_language"\n'
        f'model = "{weights.as_posix()}"\n',
    )
    report_ok = run_doctor(cfg_ok, private_dir=tmp_path / "no-private")
    assert report_ok["ok"] is True
    assert _by_name(report_ok)["specialist:detect_language"]["status"] == "ok"


def test_doctor_disabled_specialist_weights_are_not_required(tmp_path, model):
    cfg = _write_config(
        tmp_path / "gate.toml",
        model,
        "\n[specialists.detect_language]\n"
        "enabled = false\n"
        'kind = "windup_language"\n'
        'model = "missing.pt"\n',
    )

    report = run_doctor(cfg, private_dir=tmp_path / "no-private")

    assert report["ok"] is True
    assert "specialist:detect_language" not in _by_name(report)


def test_doctor_bad_config_is_error(tmp_path):
    bad_toml = tmp_path / "bad.toml"
    bad_toml.write_text("[router\n", encoding="utf-8")
    report = run_doctor(bad_toml, private_dir=tmp_path / "no-private")

    assert report["ok"] is False
    checks = _by_name(report)
    assert checks["config"]["status"] == "error"
    assert "router_model" not in checks

    unknown_key = tmp_path / "unknown.toml"
    unknown_key.write_text("[router]\nextra = 1\n", encoding="utf-8")
    report_unknown = run_doctor(unknown_key, private_dir=tmp_path / "no-private")
    assert report_unknown["ok"] is False
    assert _by_name(report_unknown)["config"]["status"] == "error"


def test_doctor_warns_about_open_private_dir_permissions(tmp_path, model):
    private = tmp_path / "data" / "private"
    private.mkdir(parents=True)
    private.chmod(0o755)
    cfg = _write_config(tmp_path / "gate.toml", model)

    report = run_doctor(cfg, private_dir=private)

    assert report["ok"] is True
    check = _by_name(report)["private_data"]
    assert check["status"] == "warn"
    assert "0755" in check["detail"]

    private_as_file = tmp_path / "not-a-dir"
    private_as_file.write_text("x", encoding="utf-8")
    report_file = run_doctor(cfg, private_dir=private_as_file)
    assert report_file["ok"] is False
    assert _by_name(report_file)["private_data"]["status"] == "error"


def test_doctor_unix_socket_length_limit(tmp_path, model):
    cfg = _write_config(tmp_path / "gate.toml", model)
    too_long = tmp_path / "nested" / ("x" * 120) / "gate.sock"

    report = run_doctor(cfg, too_long, private_dir=tmp_path / "no-private")

    assert report["ok"] is False
    check = _by_name(report)["unix_socket_path"]
    assert check["status"] == "error"
    assert "104" in check["detail"] or "108" in check["detail"]
    assert "AF_UNIX" in check["detail"]


def test_doctor_unix_socket_parent_permissions_and_collision(tmp_path, model):
    cfg = _write_config(tmp_path / "gate.toml", model)
    short_dir = Path(tempfile.mkdtemp(prefix="wgd-", dir="/tmp"))
    try:
        socket_path = short_dir / "gate.sock"
        short_dir.chmod(0o755)
        report = run_doctor(cfg, socket_path, private_dir=tmp_path / "no-private")
        assert _by_name(report)["unix_socket_path"]["status"] == "ok"
        parent = _by_name(report)["unix_socket_parent"]
        assert parent["status"] == "warn"
        assert "0755" in parent["detail"]

        short_dir.chmod(0o700)
        report_private = run_doctor(cfg, socket_path, private_dir=tmp_path / "no-private")
        assert _by_name(report_private)["unix_socket_parent"]["status"] == "ok"
        assert report_private["ok"] is True

        socket_path.write_text("not a socket", encoding="utf-8")
        report_collision = run_doctor(cfg, socket_path, private_dir=tmp_path / "no-private")
        assert report_collision["ok"] is False
        assert _by_name(report_collision)["unix_socket_path"]["status"] == "error"
        assert "not a Unix socket" in _by_name(report_collision)["unix_socket_path"]["detail"]
    finally:
        shutil.rmtree(short_dir, ignore_errors=True)


def test_doctor_reports_uninspectable_optional_package(tmp_path, model, monkeypatch):
    cfg = _write_config(tmp_path / "gate.toml", model)
    original_find_spec = importlib.util.find_spec

    def fake_find_spec(name: str, package: str | None = None) -> ModuleSpec | None:
        if name == "torch":
            raise ValueError("broken spec")
        return original_find_spec(name, package)

    monkeypatch.setattr("importlib.util.find_spec", fake_find_spec)

    report = run_doctor(cfg, private_dir=tmp_path / "no-private")

    check = _by_name(report)["package:torch"]
    assert check["status"] == "warn"
    assert "cannot inspect torch" in check["detail"]


def test_doctor_import_does_not_load_heavy_modules(tmp_path):
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    code = (
        "import json, sys\n"
        "import windup_gate.doctor\n"
        "heavy = [m for m in ('torch', 'sklearn', 'sentence_transformers', 'joblib') "
        "if m in sys.modules]\n"
        "print(json.dumps(heavy))\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        text=True,
        capture_output=True,
        env=env,
        cwd=tmp_path,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == []


def test_doctor_checks_tool_hints_catalog(tmp_path, model):
    catalog = tmp_path / "catalog.json"
    extra = f'\n[specialists.translate]\nkind = "tool_hints"\ncatalog = "{catalog.as_posix()}"\n'
    cfg = _write_config(tmp_path / "gate.toml", model, extra)

    missing = _by_name(run_doctor(cfg, private_dir=tmp_path / "no-private"))
    assert missing["specialist:translate"]["status"] == "error"
    assert "Tool catalog not found" in missing["specialist:translate"]["detail"]

    catalog.write_text('{"tools": []}', encoding="utf-8")
    broken = _by_name(run_doctor(cfg, private_dir=tmp_path / "no-private"))
    assert broken["specialist:translate"]["status"] == "error"
    assert "nonempty 'tools' list" in broken["specialist:translate"]["detail"]

    catalog.write_text(
        '{"tools": [{"id": "t", "name": "T", "description": "d", "keywords": ["k"]}]}',
        encoding="utf-8",
    )
    present = _by_name(run_doctor(cfg, private_dir=tmp_path / "no-private"))
    assert present["specialist:translate"]["status"] == "ok"
    assert "Tool catalog valid" in present["specialist:translate"]["detail"]
