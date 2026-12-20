"""Read-only, offline local diagnostics for ``windup-gate doctor``.

Never loads model weights, never imports heavy ML packages (torch, sklearn,
sentence-transformers) and never touches the network.
"""

import importlib.util
import stat
import sys
from pathlib import Path
from typing import Any

from windup_gate.config import ConfigError, GateConfig, load_config

MIN_PYTHON = (3, 11)
OPTIONAL_PACKAGES: tuple[tuple[str, str], ...] = (
    ("torch", "the optional language specialist"),
    ("ftfy", "the optional language specialist"),
    ("sentence_transformers", "the optional embeddings comparator"),
)
DEFAULT_PRIVATE_DIR = Path("data/private")
# AF_UNIX sun_path includes a trailing NUL byte: 104 bytes on macOS, 108 on Linux.
UNIX_SOCKET_PATH_LIMIT = 104 if sys.platform == "darwin" else 108


def _check(name: str, status: str, detail: str) -> dict[str, str]:
    return {"name": name, "status": status, "detail": detail}


def _package_check(package: str, purpose: str) -> dict[str, str]:
    name = f"package:{package}"
    try:
        available = importlib.util.find_spec(package) is not None
    except (ImportError, ValueError) as exc:
        return _check(name, "warn", f"cannot inspect {package}: {exc}")
    if available:
        return _check(name, "ok", f"{package} is installed")
    return _check(name, "warn", f"{package} is not installed (optional; needed for {purpose})")


def _directory_check(name: str, path: Path, missing_detail: str) -> dict[str, str]:
    if not path.exists() and not path.is_symlink():
        return _check(name, "ok", missing_detail)
    if not path.is_dir():
        return _check(name, "error", f"{path} exists but is not a directory")
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode & 0o077:
        return _check(name, "warn", f"{path} has permissions {mode:04o}; recommended 0700")
    return _check(name, "ok", f"{path} has permissions {mode:04o}")


def _check_socket_path(socket_path: Path) -> dict[str, str]:
    raw = str(socket_path)
    length = len(raw.encode("utf-8"))
    max_bytes = UNIX_SOCKET_PATH_LIMIT - 1
    if length > max_bytes:
        return _check(
            "unix_socket_path",
            "error",
            f"Unix socket path is {length} bytes; AF_UNIX allows at most "
            f"{max_bytes} bytes plus NUL terminator ({UNIX_SOCKET_PATH_LIMIT} bytes total)",
        )
    if not socket_path.exists() and not socket_path.is_symlink():
        return _check(
            "unix_socket_path",
            "ok",
            f"{socket_path} fits the AF_UNIX limit ({length}/{max_bytes} bytes)",
        )
    try:
        mode = socket_path.lstat().st_mode
    except OSError as exc:
        return _check(
            "unix_socket_path", "error", f"Cannot inspect existing path {socket_path}: {exc}"
        )
    if stat.S_ISSOCK(mode):
        return _check("unix_socket_path", "ok", f"Existing Unix socket at {socket_path}")
    return _check(
        "unix_socket_path",
        "error",
        f"{socket_path} exists and is not a Unix socket; serve refuses to overwrite it",
    )


def run_doctor(
    config_path: Path | None = None,
    socket_path: Path | None = None,
    *,
    private_dir: Path = DEFAULT_PRIVATE_DIR,
) -> dict[str, Any]:
    """Run read-only diagnostics and return JSON-ready checks."""
    checks: list[dict[str, str]] = []
    version = sys.version_info
    python_ok = (version.major, version.minor) >= MIN_PYTHON
    checks.append(
        _check(
            "python",
            "ok" if python_ok else "error",
            f"Python {version.major}.{version.minor}.{version.micro} "
            f"(requires >= {MIN_PYTHON[0]}.{MIN_PYTHON[1]})",
        )
    )

    checks.extend(_package_check(package, purpose) for package, purpose in OPTIONAL_PACKAGES)

    config: GateConfig | None = None
    if config_path is None:
        config = GateConfig()
        checks.append(_check("config", "ok", "no --config given; using built-in defaults"))
    else:
        try:
            config = load_config(config_path)
        except ConfigError as exc:
            checks.append(_check("config", "error", str(exc)))
        else:
            checks.append(_check("config", "ok", f"{config_path} is valid"))

    if config is not None:
        if config.router_model.is_file():
            checks.append(
                _check("router_model", "ok", f"Router model found: {config.router_model}")
            )
        else:
            checks.append(
                _check(
                    "router_model",
                    "error",
                    f"Router model not found: {config.router_model}",
                )
            )
        for spec in config.specialists:
            if not spec.enabled or spec.settings is None:
                continue
            name = f"specialist:{spec.label}"
            for what, path in spec.settings.required_files():
                if path.is_file():
                    checks.append(_check(name, "ok", f"{what} found: {path}"))
                else:
                    checks.append(_check(name, "error", f"{what} not found: {path}"))

    checks.append(
        _directory_check(
            "private_data",
            private_dir,
            f"{private_dir} does not exist yet (created on first telemetry write with 0700)",
        )
    )

    if socket_path is None:
        checks.append(
            _check("unix_socket_path", "ok", "no --socket given; Unix socket not checked")
        )
    else:
        checks.append(_check_socket_path(socket_path))
        checks.append(
            _directory_check(
                "unix_socket_parent",
                socket_path.parent,
                f"{socket_path.parent} does not exist yet (serve creates it with permissions 0700)",
            )
        )

    return {
        "ok": not any(check["status"] == "error" for check in checks),
        "checks": checks,
    }
