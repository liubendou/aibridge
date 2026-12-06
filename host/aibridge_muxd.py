#!/usr/bin/env python3
"""
aibridge_muxd.py - Local Unix-Socket USB Multiplexer Daemon for sagit-ai-kernel v5
Allows multiple host processes (MCP server, pc_workspace_sync, CLI tools, async
monitors) to share the Xiaomi Mi 6 AIBridge USB interface concurrently without
libusb_claim_interface contention.
"""
import json
import os
import pickle
import signal
import socket
import struct
import threading
from aibridge_client import AIBridgeClient, MUX_SOCK_PATH


def recv_exact(conn: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            raise EOFError()
        buf.extend(chunk)
    return bytes(buf)


def send_msg(conn: socket.socket, obj):
    raw = pickle.dumps(obj, protocol=pickle.HIGHEST_PROTOCOL)
    conn.sendall(struct.pack("<I", len(raw)) + raw)


def recv_msg(conn: socket.socket):
    (n,) = struct.unpack("<I", recv_exact(conn, 4))
    return pickle.loads(recv_exact(conn, n))


class MuxServer:
    def __init__(self, sock_path: str = MUX_SOCK_PATH):
        self.sock_path = sock_path
        self.usb = AIBridgeClient(use_mux=False)
        self.lock = threading.Lock()

    def handle_client(self, conn: socket.socket):
        try:
            while True:
                req = recv_msg(conn)
                cmd = req["cmd"]
                args = req.get("args", ())
                kwargs = req.get("kwargs", {})
                try:
                    with self.lock:
                        fn = getattr(self.usb, cmd)
                        res = fn(*args, **kwargs)
                    send_msg(conn, {"ok": True, "res": res})
                except Exception as e:
                    send_msg(conn, {"ok": False, "err": str(e)})
        except EOFError:
            pass
        finally:
            conn.close()

    def serve_forever(self):
        if os.path.exists(self.sock_path):
            os.unlink(self.sock_path)
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(self.sock_path)
        os.chmod(self.sock_path, 0o600)
        srv.listen(32)
        stop_ev = False

        def _on_sig(signum, frame):
            nonlocal stop_ev
            stop_ev = True
            srv.close()

        signal.signal(signal.SIGTERM, _on_sig)
        signal.signal(signal.SIGINT, _on_sig)
        print(f"[aibridge_muxd] Listening on {self.sock_path} (multi-client USB sharing active)", flush=True)
        try:
            while not stop_ev:
                try:
                    conn, _ = srv.accept()
                except OSError:
                    break
                threading.Thread(target=self.handle_client, args=(conn,), daemon=True).start()
        finally:
            try:
                srv.close()
            except OSError:
                pass
            if os.path.exists(self.sock_path):
                os.unlink(self.sock_path)
            self.usb.close()


if __name__ == "__main__":
    MuxServer().serve_forever()
