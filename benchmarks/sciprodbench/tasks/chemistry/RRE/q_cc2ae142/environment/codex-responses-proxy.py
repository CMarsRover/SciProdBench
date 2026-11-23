#!/usr/bin/env python3
"""Adapt Codex CLI 0.118 Responses calls to a stricter relay.

The CLI opens a WebSocket and sends `"reasoning": null`. This relay rejects
both. The wrapper points Codex at this local proxy, which drops a null
reasoning field, turns a string into {"effort": ...}, and forwards the HTTP
body to OPENAI_BASE_URL.
"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
import http.client

UP = urlparse(os.environ["OPENAI_BASE_URL"].rstrip("/"))
HOST = "127.0.0.1"
PORT = 18765


def rewrite(raw: bytes) -> bytes:
    try:
        body = json.loads(raw)
    except Exception:
        return raw
    if not isinstance(body, dict):
        return raw
    reasoning = body.get("reasoning", "MISSING")
    if reasoning is None:
        body.pop("reasoning", None)
    elif isinstance(reasoning, str):
        body["reasoning"] = {"effort": reasoning}
    return json.dumps(body).encode()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        if self.path.split("?", 1)[0] == "/health":
            payload = b"ok"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        self.send_error(404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = rewrite(self.rfile.read(length))
        path = self.path
        if path.startswith("/v1/"):
            path = path[3:]
        upstream = (UP.path.rstrip("/") or "") + path
        conn = http.client.HTTPSConnection(UP.hostname, UP.port or 443, timeout=600)
        headers = {
            "Host": UP.hostname,
            "Authorization": self.headers.get("Authorization", ""),
            "Content-Type": self.headers.get("Content-Type", "application/json"),
            "Accept": self.headers.get("Accept", "application/json"),
            "Content-Length": str(len(raw)),
        }
        try:
            conn.request("POST", upstream, body=raw, headers=headers)
            resp = conn.getresponse()
        except Exception as exc:
            msg = str(exc).encode()
            self.send_response(502)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(msg)))
            self.end_headers()
            self.wfile.write(msg)
            return
        self.send_response(resp.status)
        for key, value in resp.getheaders():
            if key.lower() in {"transfer-encoding", "content-length", "connection"}:
                continue
            self.send_header(key, value)
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        while True:
            chunk = resp.read(8192)
            if not chunk:
                break
            self.wfile.write(f"{len(chunk):X}\r\n".encode() + chunk + b"\r\n")
            self.wfile.flush()
        self.wfile.write(b"0\r\n\r\n")
        self.wfile.flush()
        conn.close()

    def log_message(self, fmt, *args):
        return


if __name__ == "__main__":
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
