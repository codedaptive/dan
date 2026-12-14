"""A local HTTP endpoint with the same routes as the fake."""
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from dan.adapters.net import HttpNet
from dan.fakes.clock import FakeClock
from dan.fakes.net import FakeNet

ROUTES = {("POST", "/rpc"): (b'{"ok":true}', 200, 0), ("GET", "/rpc"): (b"\xff", 200, 0),
          ("GET", "/slow"): (b"late", 200, 0.2), ("POST", "/bad"): (b"", 503, 0)}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = self.rfile.read(int(self.headers["Content-Length"])) if "Content-Length" in self.headers else None
        self.server.received.append((self.command, self.path, body, self.headers))
        payload, status, delay = ROUTES.get((self.command, self.path), (b"", 404, 0))
        time.sleep(delay)
        try:
            self.send_response(status)
            self.end_headers()
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass

    do_POST = do_GET


@pytest.fixture(params=["http", "memory"])
def transport(request):
    return HttpNet() if request.param == "http" else FakeNet(FakeClock())


@pytest.fixture
def endpoint(transport, monkeypatch):
    if isinstance(transport, FakeNet):
        url = "http://localhost"
        for (method, path), (body, status, delay) in ROUTES.items():
            transport.route(method, url + path, body, status=status, delay=delay)
        yield transport, url, transport.requests
        return
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    try:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    except PermissionError as exc:
        pytest.skip(f"loopback listener unavailable: {exc}")
    with server:
        server.received = []
        thread = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        try:
            yield transport, f"http://127.0.0.1:{server.server_port}", server.received
        finally:
            server.shutdown()
            thread.join()
