"""Routes are keyed by verb and URL. Delays model socket waits without sleeping."""
from urllib.parse import urlsplit

from dan.fakes.clock import FakeClock
from dan.model.errors import NetworkError
from dan.ports.net import Net


class FakeNet(Net):
    def __init__(self, clock: FakeClock):
        self.clock = clock
        self.routes = {}
        self.requests = []

    def route(self, method: str, url: str, body: bytes, *, status: int = 200, delay: float = 0):
        self.routes[method, url] = (body, status, delay)

    def _request(self, method, url, body, timeout, headers):
        self.requests.append((method, url, body, dict(headers or {}), timeout))
        try:
            parts = urlsplit(url)
        except ValueError as exc:
            raise NetworkError(str(exc)) from exc
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise NetworkError("expected an HTTP URL")
        response, status, delay = self.routes.get((method, url), (b"", 404, 0))
        self.clock.sleep(max(0, min(timeout, delay)))
        if timeout <= 0 or delay > timeout:
            raise NetworkError("timed out", timeout=True)
        if not 200 <= status < 300:
            raise NetworkError(f"HTTP Error {status}", status)
        return response
