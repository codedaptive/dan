"""HTTP transport only. The caller owns JSON-RPC and tool error handling."""
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from dan.model.errors import NetworkError


class HttpNet:
    def post(self, url, body, *, timeout, headers=None):
        return self._request("POST", url, body, timeout, headers)

    def get(self, url, *, timeout, headers=None):
        return self._request("GET", url, None, timeout, headers)

    def _request(self, method, url, body, timeout, headers):
        try:
            request = Request(url, data=body, method=method, headers=headers or {})
            if request.type not in ("http", "https") or not request.host:
                raise NetworkError("expected an HTTP URL")
            with urlopen(request, timeout=timeout) as reply:
                return reply.read()
        except HTTPError as exc:
            exc.close()
            raise NetworkError(str(exc), exc.code) from exc
        except (OSError, ValueError, HTTPException) as exc:
            raise NetworkError(str(exc)) from exc
