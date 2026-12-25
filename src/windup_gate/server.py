"""Local loopback / Unix-socket daemon and fail-safe preflight client.

Uses only the Python standard library. The server binds exclusively to
127.0.0.1 or a local Unix domain socket (never exposed to the network) and
keeps the loaded router and lazily warmed specialists in memory.
"""

import contextlib
import hmac
import http.client
import json
import math
import os
import signal
import socket
import socketserver
import stat
import sys
import threading

if os.name == "posix":
    import fcntl
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlparse

from windup_gate.config import BuiltGate
from windup_gate.specialists.base import SpecialistError, WarmableSpecialist
from windup_gate.types import (
    Decision,
    Request,
    deserialize_decision,
    deserialize_request,
    serialize_decision,
    serialize_request,
)

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost"})
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
DEFAULT_CLIENT_TIMEOUT = 2.0
DEFAULT_REQUEST_TIMEOUT = 10.0
DEFAULT_LOCK_TIMEOUT = 5.0
MAX_CLIENT_RESPONSE_BYTES = 512 * 1024


def _reject_json_constant(token: str) -> Any:
    raise ValueError(f"Non-standard JSON constant not allowed: {token!r}")


def _parse_finite_float(raw: str) -> float:
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError(f"Non-finite float literal not allowed: {raw!r}")
    return value


def _loads_strict_json(raw: bytes) -> Any:
    return json.loads(
        raw.decode("utf-8"),
        parse_constant=_reject_json_constant,
        parse_float=_parse_finite_float,
    )


def _dumps_strict_json(payload: Any) -> bytes:
    try:
        return json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except UnicodeEncodeError:
        # Lone surrogates or other non-UTF-8 encodable characters: fall back to
        # ASCII escaping so the response is always valid UTF-8 JSON.
        return json.dumps(payload, ensure_ascii=True, allow_nan=False).encode("utf-8")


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


def _validate_auth_token(token: str) -> str:
    """Require printable ASCII without spaces; never echo the value."""
    if not token or not all("!" <= char <= "~" for char in token):
        raise ValueError("auth token must be nonempty printable ASCII without whitespace")
    return token


def read_auth_token(env_name: str) -> str:
    """Read a Bearer token from the environment, failing closed when it is missing."""
    token = os.environ.get(env_name)
    if not token:
        # The name is not echoed: a token pasted in its place would leak to stderr.
        raise ValueError("The variable named by --auth-token-env is unset or empty")
    return _validate_auth_token(token)


def _check_tcp_auth(token: str | None, socket_path: Path | None) -> None:
    if token is None:
        return
    _validate_auth_token(token)
    if socket_path is not None:
        raise ValueError("auth_token applies to TCP only; Unix sockets use permissions")


def _parse_content_length(raw: str | None) -> int | None:
    """Return the declared body length, or None when missing or malformed."""
    if raw is None or not raw.isascii() or not raw.isdigit() or len(raw) > 18:
        return None
    return int(raw)


def _validate_positive_timeout(name: str, value: float) -> float:
    if isinstance(value, bool) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a finite positive number")
    return float(value)


class DaemonBusyError(RuntimeError):
    """Raised when the daemon lock cannot be acquired within lock_timeout."""


class GateService:
    """Transport-agnostic service wrapping a loaded BuiltGate with thread-safe locking."""

    def __init__(
        self,
        built: BuiltGate,
        *,
        lock_timeout: float = DEFAULT_LOCK_TIMEOUT,
    ) -> None:
        self.built = built
        self.lock_timeout = _validate_positive_timeout("lock_timeout", lock_timeout)
        self.max_body_bytes = max(256 * 1024, built.gate.policy.max_chars * 8)
        self._lock = threading.Lock()

    def health(self) -> dict[str, Any]:
        gate = self.built.gate
        return {
            "status": "ok",
            "router_loaded": gate.router is not None,
            "router_error": self.built.router_error,
            "router_labels": list(gate.router.labels) if gate.router is not None else [],
            "specialists": sorted(gate.specialists),
        }

    def warmup(self) -> None:
        """Warm each capable specialist once; failures are reported and never raised."""
        for label, specialist in self.built.gate.specialists.items():
            if isinstance(specialist, WarmableSpecialist):
                self._warm_one(label, specialist)

    def _warm_one(self, label: str, specialist: WarmableSpecialist) -> None:
        try:
            with self._lock:
                specialist.warmup()
            return
        except SpecialistError as exc:
            detail = f"{type(exc).__name__}: {exc}"
        except Exception as exc:  # noqa: BLE001 - warmup must not kill the daemon
            detail = type(exc).__name__  # unexpected messages may carry sensitive data
        print(f"Warmup of {label!r} failed: {detail}", file=sys.stderr, flush=True)

    def analyze(self, request: Request) -> Decision:
        if not self._lock.acquire(timeout=self.lock_timeout):
            raise DaemonBusyError("Daemon is busy processing another request")
        try:
            return self.built.gate.analyze(request)
        finally:
            self._lock.release()


def _make_handler(
    service: GateService,
    request_timeout: float,
    *,
    require_loopback_host: bool,
    auth_token: str | None = None,
) -> type[BaseHTTPRequestHandler]:
    class _GateRequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = request_timeout

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_bytes(self, status: int, body: bytes) -> None:
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                return

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            self._send_bytes(status, _dumps_strict_json(payload))

        def _check_host(self) -> bool:
            if not require_loopback_host:
                return True
            if not isinstance(self.server, ThreadingHTTPServer):
                self._send_json(500, {"error": "misconfigured_server"})
                return False
            bound_port = self.server.server_address[1]
            allowed = {f"127.0.0.1:{bound_port}", f"localhost:{bound_port}"}
            host = (self.headers.get("Host") or "").strip().lower()
            if host not in allowed:
                self._send_json(403, {"error": "invalid Host header"})
                return False
            return True

        def _check_auth(self) -> bool:
            if auth_token is None:
                return True
            given = (self.headers.get("Authorization") or "").encode("latin-1", "replace")
            if hmac.compare_digest(given, f"Bearer {auth_token}".encode("ascii")):
                return True
            # Drain a bounded body so closing the socket does not reset the client's read.
            length = _parse_content_length(self.headers.get("Content-Length"))
            if length is not None and length <= service.max_body_bytes:
                self.rfile.read(length)
            self._send_json(401, {"error": "unauthorized"})
            return False

        def do_GET(self) -> None:
            if not self._check_host() or not self._check_auth():
                return
            if self.path == "/health":
                self._send_json(200, service.health())
                return
            self._send_json(404, {"error": "not_found"})

        def do_POST(self) -> None:
            if not self._check_host() or not self._check_auth():
                return
            if self.path != "/preflight":
                self._send_json(404, {"error": "not_found"})
                return
            raw_content_type = self.headers.get("Content-Type") or ""
            media_type = raw_content_type.split(";", 1)[0].strip().lower()
            if media_type != "application/json":
                self._send_json(415, {"error": "Content-Type must be application/json"})
                return
            content_length = _parse_content_length(self.headers.get("Content-Length"))
            if content_length is None:
                self._send_json(400, {"error": "missing or invalid Content-Length header"})
                return
            if content_length > service.max_body_bytes:
                self._send_json(413, {"error": "request body exceeds size limit"})
                return
            raw_body = self.rfile.read(content_length)
            try:
                decoded = _loads_strict_json(raw_body)
                request = deserialize_request(decoded, require_absolute_workspace=True)
            except (UnicodeDecodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
                self._send_json(400, {"error": str(exc)})
                return
            try:
                decision = service.analyze(request)
                body = _dumps_strict_json(serialize_decision(decision))
            except DaemonBusyError as exc:
                self._send_json(503, {"error": str(exc)})
                return
            except Exception as exc:  # noqa: BLE001 - HTTP 500 error boundary
                print(
                    f"windup-gate daemon internal error: {type(exc).__name__}: {exc}",
                    file=sys.stderr,
                    flush=True,
                )
                self._send_json(500, {"error": "internal_server_error"})
                return
            self._send_bytes(200, body)

    return _GateRequestHandler


class LocalDaemonServer(Protocol):
    service: GateService

    @property
    def endpoint(self) -> str: ...

    def serve_forever(self, poll_interval: float = 0.5) -> None: ...

    def shutdown(self) -> None: ...

    def server_close(self) -> None: ...


class GateHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        service: GateService,
        host: str,
        port: int,
        *,
        request_timeout: float,
        auth_token: str | None = None,
    ) -> None:
        self.service = service
        handler = _make_handler(
            service, request_timeout, require_loopback_host=True, auth_token=auth_token
        )
        super().__init__((host, port), handler)

    @property
    def endpoint(self) -> str:
        return f"http://{self.server_address[0]}:{self.server_address[1]}"


def _is_socket_active(path: Path) -> bool:
    """Return False only when the socket is provably stale; fail closed on other errors."""
    probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    probe.settimeout(0.2)
    try:
        probe.connect(str(path))
        return True
    except (ConnectionRefusedError, FileNotFoundError):
        return False
    except OSError:
        return True
    finally:
        probe.close()


class GateUnixServer(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(
        self,
        service: GateService,
        socket_path: Path,
        *,
        request_timeout: float,
    ) -> None:
        self.service = service
        self.socket_path = Path(socket_path)
        self._socket_inode: int | None = None
        self.socket_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        handler = _make_handler(service, request_timeout, require_loopback_host=False)

        if os.name == "posix":
            # Serialize check/unlink/bind across processes to avoid TOCTOU races
            # where two daemons both find a stale socket and the second unlinks
            # the first one's live socket.
            lock_path = Path(str(self.socket_path) + ".lock")
            lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_EX)
                self._bind_unix_socket(handler)
            finally:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
                os.close(lock_fd)
        else:
            self._bind_unix_socket(handler)

    def _bind_unix_socket(self, handler: type[BaseHTTPRequestHandler]) -> None:
        if self.socket_path.exists() or self.socket_path.is_symlink():
            mode = os.lstat(self.socket_path).st_mode
            if not stat.S_ISSOCK(mode):
                raise ValueError(f"Refusing to overwrite non-socket path: {self.socket_path}")
            if _is_socket_active(self.socket_path):
                raise ValueError(
                    f"Another daemon is already listening on socket: {self.socket_path}"
                )
            self.socket_path.unlink()
        # Restrict umask around bind() to avoid any world-accessible permission window.
        old_umask = os.umask(0o177)
        try:
            super().__init__(str(self.socket_path), handler)
            self.socket_path.chmod(0o600)
        finally:
            os.umask(old_umask)
        self._socket_inode = os.lstat(self.socket_path).st_ino

    @property
    def endpoint(self) -> str:
        return str(self.socket_path)

    def server_close(self) -> None:
        super().server_close()
        if self._socket_inode is not None:
            try:
                st = os.lstat(self.socket_path)
                if stat.S_ISSOCK(st.st_mode) and st.st_ino == self._socket_inode:
                    self.socket_path.unlink()
            except FileNotFoundError:
                pass
            except OSError as exc:
                print(
                    f"windup-gate daemon socket cleanup warning: {type(exc).__name__}: {exc}",
                    file=sys.stderr,
                )
        # Clean up the lock file (best-effort; another daemon may hold it).
        if os.name == "posix":
            lock_path = Path(str(self.socket_path) + ".lock")
            with contextlib.suppress(OSError):
                lock_path.unlink()


def create_server(
    built: BuiltGate,
    *,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    socket_path: Path | None = None,
    request_timeout: float = DEFAULT_REQUEST_TIMEOUT,
    lock_timeout: float = DEFAULT_LOCK_TIMEOUT,
    auth_token: str | None = None,
) -> LocalDaemonServer:
    """Create a loopback TCP or Unix-socket server backed by a loaded BuiltGate."""
    timeout = _validate_positive_timeout("request_timeout", request_timeout)
    service = GateService(built, lock_timeout=lock_timeout)
    _check_tcp_auth(auth_token, socket_path)
    if socket_path is not None:
        return GateUnixServer(service, socket_path, request_timeout=timeout)
    safe_host = validate_loopback_host(host)
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
        raise ValueError("port must be an integer between 0 and 65535")
    return GateHTTPServer(service, safe_host, port, request_timeout=timeout, auth_token=auth_token)


def serve_until_signal(
    server: LocalDaemonServer, *, on_ready: Callable[[], None] | None = None
) -> None:
    """Install SIGINT/SIGTERM handlers before signaling readiness, then serve cleanly."""
    stop_started = threading.Event()

    def _trigger_shutdown(_signum: int, _frame: Any) -> None:
        if not stop_started.is_set():
            stop_started.set()
            threading.Thread(target=server.shutdown, daemon=True).start()

    prev_sigterm = signal.getsignal(signal.SIGTERM)
    prev_sigint = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGTERM, _trigger_shutdown)
    signal.signal(signal.SIGINT, _trigger_shutdown)
    try:
        if on_ready is not None:
            on_ready()
        server.serve_forever()
    finally:
        signal.signal(signal.SIGTERM, prev_sigterm)
        signal.signal(signal.SIGINT, prev_sigint)
        server.server_close()


class _UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, socket_path: Path, timeout: float) -> None:
        super().__init__("localhost", timeout=timeout)
        self._socket_path = Path(socket_path)

    def connect(self) -> None:
        st = os.lstat(self._socket_path)
        if not stat.S_ISSOCK(st.st_mode):
            raise OSError(f"Refusing to connect to non-socket path: {self._socket_path}")
        if st.st_uid != os.geteuid():
            raise PermissionError(
                f"Refusing to connect to socket owned by uid {st.st_uid}: {self._socket_path}"
            )
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        sock.connect(str(self._socket_path))
        self.sock = sock


@dataclass(frozen=True)
class _TcpTarget:
    host: str
    port: int
    base_path: str
    timeout: float
    auth_token: str | None = field(default=None, repr=False)

    def open_connection(self) -> http.client.HTTPConnection:
        return http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)


@dataclass(frozen=True)
class _UnixTarget:
    socket_path: Path
    timeout: float
    base_path: str = ""
    auth_token: None = None

    def open_connection(self) -> http.client.HTTPConnection:
        return _UnixHTTPConnection(self.socket_path, timeout=self.timeout)


DaemonTarget = _TcpTarget | _UnixTarget


def _parse_daemon_target(
    *, url: str | None, socket_path: Path | None, timeout: float, auth_token: str | None
) -> DaemonTarget:
    valid_timeout = _validate_positive_timeout("timeout", timeout)
    _check_tcp_auth(auth_token, socket_path)
    if socket_path is not None:
        if url is not None:
            raise ValueError("Provide either url or socket_path, not both")
        return _UnixTarget(socket_path=Path(socket_path), timeout=valid_timeout)
    if url is None:
        raise ValueError("Provide either url or socket_path")
    host, port, base_path = validate_loopback_url(url)
    return _TcpTarget(host, port, base_path, valid_timeout, auth_token)


def _with_peer_text(message: str, token: str | None, peer_text: object) -> str:
    """Append what the peer sent, unless it could have echoed the Authorization header."""
    return message if token is not None else f"{message}: {peer_text}"


def _http_json_request(
    target: DaemonTarget,
    method: str,
    endpoint: str,
    *,
    body: dict[str, Any] | None = None,
) -> tuple[int, Any]:
    try:
        return _exchange_json(target, method, endpoint, body)
    except TypeError as exc:
        # http.client on Python < 3.13 can raise this while parsing the peer's headers.
        raise ValueError(f"Daemon sent a malformed response ({type(exc).__name__})") from None
    except (http.client.HTTPException, ValueError) as exc:
        if target.auth_token is None:
            raise
        # These messages quote the peer, so only the exception type is kept.
        kind = (
            http.client.HTTPException if isinstance(exc, http.client.HTTPException) else ValueError
        )
        raise kind(f"Daemon sent a malformed response ({type(exc).__name__})") from None


def _exchange_json(
    target: DaemonTarget, method: str, endpoint: str, body: dict[str, Any] | None
) -> tuple[int, Any]:
    conn = target.open_connection()
    try:
        headers: dict[str, str] = {"Accept": "application/json"}
        if target.auth_token is not None:
            headers["Authorization"] = f"Bearer {target.auth_token}"
        encoded_body: bytes | None = None
        if body is not None:
            encoded_body = _dumps_strict_json(body)
            headers["Content-Type"] = "application/json; charset=utf-8"
            headers["Content-Length"] = str(len(encoded_body))
        conn.request(method, f"{target.base_path}{endpoint}", body=encoded_body, headers=headers)
        response = conn.getresponse()
        raw = response.read(MAX_CLIENT_RESPONSE_BYTES + 1)
        status = response.status
    finally:
        conn.close()
    if len(raw) > MAX_CLIENT_RESPONSE_BYTES:
        raise ValueError(f"Daemon response exceeds {MAX_CLIENT_RESPONSE_BYTES} bytes")
    try:
        parsed = _loads_strict_json(raw)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise ValueError(f"Daemon returned invalid JSON (status {status}): {exc}") from exc
    return status, parsed


def check_health(
    *,
    url: str | None = None,
    socket_path: Path | None = None,
    timeout: float = DEFAULT_CLIENT_TIMEOUT,
    auth_token: str | None = None,
) -> dict[str, Any]:
    """Query GET /health on a running local daemon."""
    target = _parse_daemon_target(
        url=url, socket_path=socket_path, timeout=timeout, auth_token=auth_token
    )
    status, payload = _http_json_request(target, "GET", "/health")
    if status != 200 or not isinstance(payload, dict):
        message = f"Daemon health check failed (status {status})"
        raise RuntimeError(_with_peer_text(message, auth_token, payload))
    return payload


def _daemon_fallback(request: Request, reason: str, error: str) -> Decision:
    return Decision(request=request, route="fallback", reason=reason, handler=None, error=error)


def preflight_via_daemon(
    request: Request,
    *,
    url: str | None = None,
    socket_path: Path | None = None,
    timeout: float = DEFAULT_CLIENT_TIMEOUT,
    auth_token: str | None = None,
) -> Decision:
    """Send a preflight request to the local daemon; never block on daemon failure."""
    target = _parse_daemon_target(
        url=url, socket_path=socket_path, timeout=timeout, auth_token=auth_token
    )
    resolved_request = (
        replace(request, workspace=request.workspace.resolve())
        if request.workspace is not None and not request.workspace.is_absolute()
        else request
    )
    try:
        status, payload = _http_json_request(
            target, "POST", "/preflight", body=serialize_request(resolved_request)
        )
    except TimeoutError as exc:
        return _daemon_fallback(
            resolved_request, "daemon_timeout", f"Daemon timed out after {target.timeout}s: {exc}"
        )
    except (OSError, http.client.HTTPException) as exc:
        return _daemon_fallback(resolved_request, "daemon_unavailable", str(exc))
    except ValueError as exc:
        return _daemon_fallback(resolved_request, "daemon_protocol_error", str(exc))

    if status != 200:
        detail = payload.get("error") if isinstance(payload, dict) else str(payload)
        message = _with_peer_text(f"Daemon returned HTTP {status}", auth_token, detail)
        return _daemon_fallback(resolved_request, "daemon_protocol_error", message)
    try:
        return deserialize_decision(payload, resolved_request)
    except ValueError as exc:
        message = _with_peer_text("Invalid daemon response", auth_token, exc)
        return _daemon_fallback(resolved_request, "daemon_protocol_error", message)
