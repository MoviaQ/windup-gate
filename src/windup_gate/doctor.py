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
UNIX_SOCKET_PATH_LIMITS: dict[str, int] = {"darwin": 104}
DEFAULT_UNIX_SOCKET_PATH_LIMIT = 108


def _check(name: str, status: str, detail: str) -> dict[str, str]:
    return {"name": name, "status": status, "detail": detail}


def _package_available(module_name: str) -> bool:
    try:
        return importlib.util.find_spec(module_name) is not None
    except (ImportError, ValueError):
        return False


def _permission_bits(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def _unix_socket_limit() -> int:
    return UNIX_SOCKET_PATH_LIMITS.get(sys.platform, DEFAULT_UNIX_SOCKET_PATH_LIMIT)


def _check_private_dir(private_dir: Path) -> dict[str, str]:
    if not private_dir.exists() and not private_dir.is_symlink():
        return _check(
            "private_data",
            "ok",
            f"{private_dir} does not exist yet (created on first telemetry write with 0700)",
        )
    if not private_dir.is_dir():
        return _check("private_data", "error", f"{private_dir} exists but is not a directory")
    mode = _permission_bits(private_dir)
    if mode & 0o077:
        return _check(
            "private_data",
            "warn",
            f"{private_dir} has permissions {mode:04o}; recommended 0700 (owner-only)",
        )
    return _check("private_data", "ok", f"{private_dir} exists with permissions {mode:04o}")


def _check_socket_path(socket_path: Path) -> list[dict[str, str]]:
    raw = str(socket_path)
    length = len(raw.encode("utf-8"))
    limit = _unix_socket_limit()
    max_bytes = limit - 1
    checks: list[dict[str, str]] = []
    if length > max_bytes:
        checks.append(
            _check(
                "unix_socket_path",
                "error",
                f"Unix socket path is {length} bytes; AF_UNIX allows at most "
                f"{max_bytes} bytes plus NUL terminator ({limit} bytes total)",
            )
        )
    elif socket_path.exists() or socket_path.is_symlink():
        try:
            mode = socket_path.lstat().st_mode
        except OSError as exc:
            checks.append(
                _check(
                    "unix_socket_path",
                    "error",
                    f"Cannot inspect existing path {socket_path}: {exc}",
                )
            )
        else:
            if stat.S_ISSOCK(mode):
                checks.append(
                    _check("unix_socket_path", "ok", f"Existing Unix socket at {socket_path}")
                )
            else:
                checks.append(
                    _check(
                        "unix_socket_path",
                        "error",
                        f"{socket_path} exists and is not a Unix socket; "
                        "serve refuses to overwrite it",
                    )
                )
    else:
        checks.append(
            _check(
                "unix_socket_path",
                "ok",
                f"{socket_path} fits the AF_UNIX limit ({length}/{max_bytes} bytes)",
            )
        )

    parent = socket_path.parent
    if not parent.exists():
        checks.append(
            _check(
                "unix_socket_parent",
                "ok",
                f"{parent} does not exist yet (serve creates it with permissions 0700)",
            )
        )
    elif not parent.is_dir():
        checks.append(
            _check("unix_socket_parent", "error", f"{parent} exists but is not a directory")
        )
    else:
        mode = _permission_bits(parent)
        if mode & 0o077:
            checks.append(
                _check(
                    "unix_socket_parent",
                    "warn",
                    f"{parent} has permissions {mode:04o}; recommended 0700 (owner-only)",
                )
            )
        else:
            checks.append(
                _check(
                    "unix_socket_parent",
                    "ok",
                    f"{parent} has permissions {mode:04o}",
                )
            )
    return checks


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

    for package, purpose in OPTIONAL_PACKAGES:
        if _package_available(package):
            checks.append(_check(f"package:{package}", "ok", f"{package} is installed"))
        else:
            checks.append(
                _check(
                    f"package:{package}",
                    "warn",
                    f"{package} is not installed (optional; needed for {purpose})",
                )
            )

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
            if not spec.enabled or spec.model is None:
                continue
            name = f"specialist:{spec.label}"
            if spec.model.is_file():
                checks.append(_check(name, "ok", f"Weights found: {spec.model}"))
            else:
                checks.append(_check(name, "error", f"Weights not found: {spec.model}"))

    checks.append(_check_private_dir(private_dir))

    if socket_path is None:
        checks.append(
            _check("unix_socket_path", "ok", "no --socket given; Unix socket not checked")
        )
    else:
        checks.extend(_check_socket_path(socket_path))

    return {
        "ok": not any(check["status"] == "error" for check in checks),
        "checks": checks,
    }
