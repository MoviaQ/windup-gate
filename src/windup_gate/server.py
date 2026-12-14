"""Local loopback / Unix-socket daemon and fail-safe preflight client.

Uses only the Python standard library. The server binds exclusively to
127.0.0.1 or a local Unix domain socket (never exposed to the network) and
keeps the loaded router and lazily warmed specialists in memory.
"""

import http.client
import json
import math
import os
import socket
import socketserver
import stat
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from windup_gate.config import BuiltGate
from windup_gate.types import (
    Decision,
    Request,
    deserialize_decision,
    serialize_decision,
    serialize_request,
)

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost"})
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
DEFAULT_CLIENT_TIMEOUT = 2.0
DEFAULT_REQUEST_TIMEOUT = 10.0

_REQUEST_KEYS = frozenset({"text", "target_text", "requires_history", "workspace", "extra"})


def validate_loopback_host(host: str) -> str:
    """Restrict server binding strictly to loopback (127.0.0.1)."""
    normalized = host.strip().lower()
    if normalized not in LOOPBACK_HOSTS:
        raise ValueError(
            f"Refusing to bind non-loopback host {host!r}; "
            "windup-gate serve only allows 127.0.0.1 or a Unix socket"
        )
    return "127.0.0.1"


def validate_loopback_url(url: str) -> tuple[str, int, str]:
    """Validate that a client daemon URL targets local HTTP on loopback only."""
    parsed = urlparse(url)
    if parsed.scheme != "http":
        raise ValueError(f"Daemon URL must use http:// on loopback, got {url!r}")
    if parsed.hostname is None or parsed.hostname.lower() not in LOOPBACK_HOSTS:
        raise ValueError(f"Daemon URL must target 127.0.0.1 or localhost, got {url!r}")
    if parsed.query or parsed.fragment or parsed.username or parsed.password:
        raise ValueError(f"Daemon URL must not include credentials, query, or fragment: {url!r}")
    port = parsed.port if parsed.port is not None else 80
    if not 1 <= port <= 65535:
        raise ValueError(f"Invalid port in daemon URL: {url!r}")
    base_path = parsed.path.rstrip("/")
    return "127.0.0.1", port, base_path


def _validate_positive_timeout(name: str, value: float) -> float:
    if isinstance(value, bool) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a finite positive number")
    return float(value)


def _parse_request_payload(payload: Any) -> Request:
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    unknown = set(payload) - _REQUEST_KEYS
    if unknown:
        raise ValueError(f"Unknown request fields: {sorted(unknown)}")
    text = payload.get("text")
    if not isinstance(text, str):
        raise ValueError("Field 'text' must be a string")
    target_text = payload.get("target_text")
    if target_text is not None and not isinstance(target_text, str):
        raise ValueError("Field 'target_text' must be a string or null")
    requires_history = payload.get("requires_history", False)
    if not isinstance(requires_history, bool):
        raise ValueError("Field 'requires_history' must be a boolean")
    raw_workspace = payload.get("workspace")
    workspace: Path | None = None
    if raw_workspace is not None:
        if not isinstance(raw_workspace, str) or not raw_workspace.strip():
            raise ValueError("Field 'workspace' must be a nonempty string or null")
        workspace = Path(raw_workspace)
    extra = payload.get("extra", {})
    if not isinstance(extra, dict):
        raise ValueError("Field 'extra' must be an object")
    return Request(
        text=text,
        target_text=target_text,
        requires_history=requires_history,
        workspace=workspace,
        extra=dict(extra),
    )


class _GateServerMixin:
    built: BuiltGate
    gate_lock: threading.Lock
    request_timeout: float
    max_body_bytes: int

    def _init_gate_state(self, built: BuiltGate, request_timeout: float) -> None:
        self.built = built
        self.gate_lock = threading.Lock()
        self.request_timeout = request_timeout
        self.max_body_bytes = max(256 * 1024, built.gate.policy.max_chars * 8)

    def health_payload(self) -> dict[str, Any]:
        gate = self.built.gate
        return {
            "status": "ok",
            "router_loaded": gate.router is not None,
            "router_error": self.built.router_error,
            "router_labels": list(gate.router.labels) if gate.router is not None else [],
            "specialists": sorted(gate.specialists),
        }


class _GateRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def setup(self) -> None:
        super().setup()
        server: Any = self.server
        self.connection.settimeout(server.request_timeout)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            return

    def do_GET(self) -> None:
        server: Any = self.server
        if self.path == "/health":
            self._send_json(200, server.health_payload())
            return
        self._send_json(404, {"error": "not_found"})

    def do_POST(self) -> None:
        server: Any = self.server
        if self.path != "/preflight":
            self._send_json(404, {"error": "not_found"})
            return
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            self._send_json(400, {"error": "missing Content-Length header"})
            return
        try:
            content_length = int(raw_length)
        except ValueError:
            self._send_json(400, {"error": "invalid Content-Length header"})
            return
        if content_length < 0:
            self._send_json(400, {"error": "negative Content-Length header"})
            return
        if content_length > server.max_body_bytes:
            self._send_json(413, {"error": "request body exceeds size limit"})
            return
        raw_body = self.rfile.read(content_length)
        try:
            decoded = json.loads(raw_body.decode("utf-8"))
            request = _parse_request_payload(decoded)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            self._send_json(400, {"error": str(exc)})
            return
        with server.gate_lock:
            decision = server.built.gate.analyze(request)
        self._send_json(200, serialize_decision(decision))


class GateHTTPServer(_GateServerMixin, ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, built: BuiltGate, host: str, port: int, *, request_timeout: float) -> None:
        self._init_gate_state(built, request_timeout)
        super().__init__((host, port), _GateRequestHandler)

    @property
    def endpoint(self) -> str:
        return f"http://{self.server_address[0]}:{self.server_address[1]}"


class GateUnixServer(_GateServerMixin, socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(self, built: BuiltGate, socket_path: Path, *, request_timeout: float) -> None:
        self._init_gate_state(built, request_timeout)
        self.socket_path = Path(socket_path)
        self.socket_path.parent.mkdir(parents=True, exist_ok=True)
        if self.socket_path.exists() or self.socket_path.is_symlink():
            mode = os.lstat(self.socket_path).st_mode
            if not stat.S_ISSOCK(mode):
                raise ValueError(f"Refusing to overwrite non-socket path: {self.socket_path}")
            self.socket_path.unlink()
        super().__init__(str(self.socket_path), _GateRequestHandler)
        os.chmod(self.socket_path, 0o600)

    @property
    def endpoint(self) -> str:
        return str(self.socket_path)

    def server_close(self) -> None:
        super().server_close()
        try:
            if self.socket_path.exists() and stat.S_ISSOCK(os.lstat(self.socket_path).st_mode):
                self.socket_path.unlink()
        except OSError:
            pass


def create_server(
    built: BuiltGate,
    *,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    socket_path: Path | None = None,
    request_timeout: float = DEFAULT_REQUEST_TIMEOUT,
) -> GateHTTPServer | GateUnixServer:
    """Create a loopback TCP or Unix-socket server backed by a loaded BuiltGate."""
    timeout = _validate_positive_timeout("request_timeout", request_timeout)
    if socket_path is not None:
        return GateUnixServer(built, socket_path, request_timeout=timeout)
    safe_host = validate_loopback_host(host)
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
        raise ValueError("port must be an integer between 0 and 65535")
    return GateHTTPServer(built, safe_host, port, request_timeout=timeout)


class _UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, socket_path: Path, timeout: float) -> None:
        super().__init__("localhost", timeout=timeout)
        self._socket_path = str(socket_path)

    def connect(self) -> None:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        sock.connect(self._socket_path)
        self.sock = sock


def _open_connection(
    *, url: str | None, socket_path: Path | None, timeout: float
) -> tuple[http.client.HTTPConnection, str]:
    valid_timeout = _validate_positive_timeout("timeout", timeout)
    if socket_path is not None:
        if url is not None:
            raise ValueError("Provide exactly one of url or socket_path")
        return _UnixHTTPConnection(Path(socket_path), timeout=valid_timeout), ""
    if url is None:
        raise ValueError("Provide exactly one of url or socket_path")
    host, port, base_path = validate_loopback_url(url)
    return http.client.HTTPConnection(host, port, timeout=valid_timeout), base_path


def _http_json_request(
    method: str,
    endpoint: str,
    *,
    url: str | None = None,
    socket_path: Path | None = None,
    body: dict[str, Any] | None = None,
    timeout: float = DEFAULT_CLIENT_TIMEOUT,
) -> tuple[int, Any]:
    conn, base_path = _open_connection(url=url, socket_path=socket_path, timeout=timeout)
    try:
        headers: dict[str, str] = {"Accept": "application/json"}
        encoded_body: bytes | None = None
        if body is not None:
            encoded_body = json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"
            headers["Content-Length"] = str(len(encoded_body))
        conn.request(method, f"{base_path}{endpoint}", body=encoded_body, headers=headers)
        response = conn.getresponse()
        raw = response.read()
        status = response.status
    finally:
        conn.close()
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Daemon returned invalid JSON (status {status}): {exc}") from exc
    return status, parsed


def check_health(
    *,
    url: str | None = None,
    socket_path: Path | None = None,
    timeout: float = DEFAULT_CLIENT_TIMEOUT,
) -> dict[str, Any]:
    """Query GET /health on a running local daemon."""
    status, payload = _http_json_request(
        "GET", "/health", url=url, socket_path=socket_path, timeout=timeout
    )
    if status != 200 or not isinstance(payload, dict):
        raise RuntimeError(f"Daemon health check failed (status {status}): {payload}")
    return payload


def preflight_via_daemon(
    request: Request,
    *,
    url: str | None = None,
    socket_path: Path | None = None,
    timeout: float = DEFAULT_CLIENT_TIMEOUT,
) -> Decision:
    """Send a preflight request to the local daemon; never block on daemon failure."""
    # Validate client target & timeout eagerly so misconfigured flags fail loudly.
    if (url is None) == (socket_path is None):
        raise ValueError("Provide exactly one of url or socket_path")
    valid_timeout = _validate_positive_timeout("timeout", timeout)
    if url is not None:
        validate_loopback_url(url)

    try:
        status, payload = _http_json_request(
            "POST",
            "/preflight",
            url=url,
            socket_path=socket_path,
            body=serialize_request(request),
            timeout=valid_timeout,
        )
    except TimeoutError as exc:
        return Decision(
            request=request,
            route="fallback",
            reason="daemon_timeout",
            handler="daemon",
            error=f"Daemon timed out after {valid_timeout}s: {exc}",
        )
    except (OSError, http.client.HTTPException, ValueError) as exc:
        return Decision(
            request=request,
            route="fallback",
            reason="daemon_unavailable",
            handler="daemon",
            error=str(exc),
        )

    if status != 200:
        detail = payload.get("error") if isinstance(payload, dict) else str(payload)
        return Decision(
            request=request,
            route="fallback",
            reason="daemon_unavailable",
            handler="daemon",
            error=f"Daemon returned HTTP {status}: {detail}",
        )
    try:
        return deserialize_decision(payload, request)
    except (ValueError, KeyError, TypeError) as exc:
        return Decision(
            request=request,
            route="fallback",
            reason="daemon_unavailable",
            handler="daemon",
            error=f"Invalid daemon response: {exc}",
        )
