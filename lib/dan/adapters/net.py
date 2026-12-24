"""HTTP transport only. The caller owns JSON-RPC and tool error handling."""
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dan.model.errors import NetworkError
from dan.ports.net import Net


class HttpNet(Net):
    def __init__(self, open_url=urlopen):
        self.open_url = open_url

    def _request(self, method, url, body, timeout, headers):
        try:
            request = Request(url, data=body, method=method, headers=headers or {})
            if request.type not in ("http", "https") or not request.host:
                raise NetworkError("expected an HTTP URL")
            with self.open_url(request, timeout=timeout) as reply:
                return reply.read()
        except HTTPError as exc:
            exc.close()
            raise NetworkError(str(exc), exc.code) from exc
        except TimeoutError as exc:
            raise NetworkError(str(exc), timeout=True) from exc
        except URLError as exc:
            raise NetworkError(str(exc), timeout=isinstance(exc.reason, TimeoutError)) from exc
        except (OSError, ValueError, HTTPException) as exc:
            raise NetworkError(str(exc)) from exc
