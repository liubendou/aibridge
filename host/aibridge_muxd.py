#!/usr/bin/env python3
"""
aibridge_muxd.py - Local Unix-Socket USB Multiplexer Daemon for AIBridge
Allows multiple host processes (MCP server, pc_workspace_sync, CLI tools, async
monitors) to share a single AIBridge USB/device connection concurrently without
libusb_claim_interface contention.

Security hardening:
  - Uses length-prefixed JSON + base64 (never pickle) with a strict 128 MiB cap.
  - Strict method allowlist (no arbitrary getattr dispatch).
  - Binds inside a private 0700 runtime directory ($XDG_RUNTIME_DIR or ~/.aibridge/run)
    with umask(0o177) held across bind() so the socket is never world-accessible.
"""
from __future__ import annotations

import json
import os
import signal
import socket
import stat
import struct
import sys
import threading
import time
from pathlib import Path

if __package__:
    from .aibridge_client import (
        AIBridgeClient,
        MAX_MUX_MSG_BYTES,
        mux_decode_value,
        mux_encode_value,
    )
else:
    _ROOT = str(Path(__file__).resolve().parent.parent)
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from aibridge_client import (
        AIBridgeClient,
        MAX_MUX_MSG_BYTES,
        mux_decode_value,
        mux_encode_value,
    )

from aibridge._common import default_mux_sock_path

ALLOWED_MUX_CMDS = frozenset({
    "ctrl_rpc",
    "wait_async_event",
    "bulk_sink_bench",
    "fs_push",
    "fs_pull",
    "frame_grab",
    "get_edition",
})


def recv_exact(conn: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            raise EOFError()
        buf.extend(chunk)
    return bytes(buf)


def send_msg(conn: socket.socket, obj) -> None:
    raw = json.dumps(mux_encode_value(obj), separators=(",", ":")).encode("utf-8")
    conn.sendall(struct.pack("<I", len(raw)) + raw)


def recv_msg(conn: socket.socket):
    (n,) = struct.unpack("<I", recv_exact(conn, 4))
    if n > MAX_MUX_MSG_BYTES:
        raise ValueError(f"Message exceeds {MAX_MUX_MSG_BYTES} byte limit")
    return mux_decode_value(json.loads(recv_exact(conn, n).decode("utf-8")))


class MuxServer:
    def __init__(self, sock_path: str | None = None, client: AIBridgeClient | None = None):
        self.sock_path = sock_path or default_mux_sock_path()
        self.usb = client if client is not None else AIBridgeClient(use_mux=False)
        self.lock = threading.Lock()

    def _wait_async_sliced(self, timeout_ms: int = 3000):
        """Poll async events in short slices so other mux clients are never starved."""
        deadline = time.perf_counter() + max(0, int(timeout_ms)) / 1000.0
        while True:
            rem_ms = int((deadline - time.perf_counter()) * 1000)
            if rem_ms <= 0:
                raise TimeoutError("No async push event within timeout")
            with self.lock:
                try:
                    return self.usb.wait_async_event(min(rem_ms, 50))
                except TimeoutError:
                    pass
            time.sleep(0.002)

    def handle_client(self, conn: socket.socket) -> None:
        try:
            while True:
                req = recv_msg(conn)
                if not isinstance(req, dict):
                    send_msg(conn, {"ok": False, "err": "Invalid request payload"})
                    continue
                cmd = req.get("cmd")
                args = req.get("args", [])
                kwargs = req.get("kwargs", {})
                if not isinstance(cmd, str) or cmd not in ALLOWED_MUX_CMDS:
                    send_msg(conn, {"ok": False, "err": f"Disallowed mux command: {cmd!r}"})
                    continue
                if not isinstance(args, (list, tuple)) or not isinstance(kwargs, dict):
                    send_msg(conn, {"ok": False, "err": "Invalid args/kwargs type"})
                    continue
                try:
                    if cmd == "wait_async_event":
                        t_ms = kwargs.get("timeout_ms", args[0] if args else 3000)
                        res = self._wait_async_sliced(int(t_ms))
                    else:
                        with self.lock:
                            fn = getattr(self.usb, cmd)
                            res = fn(*args, **kwargs)
                    send_msg(conn, {"ok": True, "res": res})
                except TimeoutError as e:
                    send_msg(conn, {"ok": False, "err": str(e), "err_type": "TimeoutError"})
                except Exception as e:
                    send_msg(conn, {"ok": False, "err": str(e), "err_type": type(e).__name__})
        except (EOFError, OSError, ValueError, json.JSONDecodeError):
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass

    def serve_forever(self) -> None:
        parent = os.path.dirname(os.path.abspath(self.sock_path))
        os.makedirs(parent, mode=0o700, exist_ok=True)
        if os.path.lexists(self.sock_path):
            st = os.lstat(self.sock_path)
            if not stat.S_ISSOCK(st.st_mode):
                raise RuntimeError(f"Refusing to unlink non-socket path: {self.sock_path}")
            os.unlink(self.sock_path)
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        old_umask = os.umask(0o177)
        try:
            srv.bind(self.sock_path)
        finally:
            os.umask(old_umask)
        os.chmod(self.sock_path, 0o600)
        srv.listen(32)
        srv.settimeout(0.5)
        stop_ev = threading.Event()

        def _on_sig(signum, frame):
            stop_ev.set()

        signal.signal(signal.SIGTERM, _on_sig)
        signal.signal(signal.SIGINT, _on_sig)
        print(f"[aibridge_muxd] Listening on {self.sock_path} (multi-client sharing active)", flush=True)
        try:
            while not stop_ev.is_set():
                try:
                    conn, _ = srv.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                threading.Thread(target=self.handle_client, args=(conn,), daemon=True).start()
        finally:
            try:
                srv.close()
            except OSError:
                pass
            if os.path.lexists(self.sock_path):
                try:
                    if stat.S_ISSOCK(os.lstat(self.sock_path).st_mode):
                        os.unlink(self.sock_path)
                except OSError:
                    pass
            self.usb.close()


def main() -> int:
    MuxServer().serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
