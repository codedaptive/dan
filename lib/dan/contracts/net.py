"""Exercise wire data and failure modes without contacting a running moot."""
import pytest

from dan.model.errors import NetworkError
from dan.ports.net import Net

pytest_plugins = ["dan.contracts.program.net"]


def test_moot_post_and_get(endpoint):
    net, url, requests = endpoint
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    assert net.post(url + "/rpc", b'{"id":1}', timeout=5, headers=headers) == b'{"ok":true}'
    assert net.get(url + "/rpc", timeout=1) == b"\xff"
    method, path, body, received, *_ = requests[0]
    assert method == "POST" and path.endswith("/rpc") and body == b'{"id":1}'
    assert all(received[key] == value for key, value in headers.items())
    assert requests[1][0] == "GET" and requests[1][2] is None


def test_http_error(endpoint):
    net, url, _ = endpoint
    with pytest.raises(NetworkError) as error:
        net.post(url + "/bad", b"x", timeout=1)
    assert error.value.status == 503
    with pytest.raises(NetworkError) as missing:
        net.get(url + "/bad", timeout=1)
    assert missing.value.status == 404


def test_timeout(endpoint):
    net, url, _ = endpoint
    with pytest.raises(NetworkError) as error:
        net.get(url + "/slow", timeout=0.03)
    assert error.value.status is None


def test_invalid_url(transport: Net):
    with pytest.raises(NetworkError):
        transport.get("file:///tmp", timeout=1)
    with pytest.raises(NetworkError):
        transport.post("invalid", b"", timeout=1)
