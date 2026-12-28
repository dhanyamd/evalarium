from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import override

import pytest

from evalarium.experimental.gabriel.shared.lib.http import (
    HttpDownloadError,
    stream_file,
)


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/ok":
            body = b"payload"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_error(404)

    @override
    def log_message(self, format: str, *args: object) -> None:
        del format, args


def _serve() -> tuple[ThreadingHTTPServer, str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    return server, f"http://{host}:{port}"


def test_stream_file_writes_the_response_body(tmp_path: Path) -> None:
    server, base = _serve()
    destination = tmp_path / "nested" / "file.bin"
    try:
        stream_file(f"{base}/ok", destination, timeout=5.0)
    finally:
        server.shutdown()
        server.server_close()

    assert destination.read_bytes() == b"payload"
    assert not destination.with_name("file.bin.part").exists()


def test_stream_file_removes_a_partial_write_on_http_error(tmp_path: Path) -> None:
    server, base = _serve()
    destination = tmp_path / "missing.bin"
    try:
        with pytest.raises(HttpDownloadError, match="download failed"):
            stream_file(f"{base}/missing", destination, timeout=5.0)
    finally:
        server.shutdown()
        server.server_close()

    assert not destination.exists()
    assert not destination.with_name("missing.bin.part").exists()


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
