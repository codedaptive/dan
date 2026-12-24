import json

import pytest

from dan.adapters.net import HttpNet
from dan.ports.net import Net

from .scratch_moot_record import ScratchMoot


class BoundNet(Net):
    def __init__(self, server: ScratchMoot, net: Net | None = None) -> None:
        self._server = server
        self._net = HttpNet() if net is None else net

    def _request(self, method, url, body, timeout, headers) -> bytes:
        if method != "POST" or url != self._server.url:
            pytest.fail(f"Expected POST to {self._server.url}, got {method} {url}")
        params = json.loads(body)["params"]
        arguments = params["arguments"]
        if "estate_id" in arguments or params["name"] != "moot_estate_status":
            if arguments.get("estate_id") != self._server.estate_id:
                pytest.fail(f"Expected estate {self._server.estate_id}, got {arguments.get('estate_id')}")
        return self._net.post(url, body, timeout=timeout, headers=headers)
