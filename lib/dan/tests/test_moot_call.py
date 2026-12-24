# codechi:test zut
import json
from dataclasses import fields

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.net import FakeNet
from dan.model.errors import NetworkError
from dan.model.moot_failure import MootFailure
from dan.ports.moot_call import moot_call
from dan.ports.net import Net
from dan.ports.session import RuntimePorts


@pytest.mark.parametrize(
    ("response", "status", "delay", "kwargs", "expected", "sent_timeout"),
    [
        pytest.param(b'{"result":{"structuredContent":{"count":3}}}', 200, 0, {}, {"count": 3}, 5, id="answer"),
        pytest.param(b'', 401, 0, {}, MootFailure("HTTP Error 401", kind="denied"), 5, id="http-401"),
        pytest.param(b'', 403, 0, {}, MootFailure("HTTP Error 403", kind="denied"), 5, id="http-403"),
        pytest.param(b'', 404, 0, {}, MootFailure("HTTP Error 404", kind="error"), 5, id="http-404"),
        pytest.param(b'', 503, 0, {}, MootFailure("HTTP Error 503", kind="error"), 5, id="http-503"),
        pytest.param(b'{}', 200, 6, {}, MootFailure("timed out", kind="timeout"), 5, id="timeout"),
        pytest.param(
            b'{"result":{"structuredContent":{"count":3}}}', 200, 6, {"timeout": 12}, {"count": 3}, 12,
            id="longer-timeout",
        ),
        pytest.param(b'not json', 200, 0, {}, MootFailure("invalid JSON", kind="error"), 5, id="bad-json"),
        pytest.param(
            b'{"jsonrpc":"2.0","id":1}', 200, 0, {},
            MootFailure("no result", kind="missing-data", reply_keys=("id", "jsonrpc"),
                        reply_types=("int", "str")), 5, id="no-result",
        ),
        pytest.param(b'[]', 200, 0, {}, MootFailure("no result", kind="missing-data"), 5, id="non-object"),
        pytest.param(
            b'{"result":null}', 200, 0, {},
            MootFailure("no result", kind="missing-data", reply_keys=("result",), reply_types=("NoneType",),
                        has_result=True), 5, id="non-dict-result",
        ),
        pytest.param(
            b'{"result":{"isError":true,"content":[{"type":"text","text":"no such tool"},'
            b'{"type":"text","text":"try again"}],"structuredContent":{"count":3}}}', 200, 0, {},
            MootFailure("no such tool\ntry again", kind="error", reply_keys=("result",), reply_types=("dict",),
                        has_result=True, has_is_error=True, has_structured_content=True), 5, id="is-error",
        ),
        pytest.param(
            b'{"result":{"isError":true,"content":[{"type":"text","text":""}]}}', 200, 0, {},
            MootFailure("tool error", kind="error", reply_keys=("result",), reply_types=("dict",),
                        has_result=True, has_is_error=True), 5, id="empty-tool-error",
        ),
        pytest.param(
            b'{"result":{}}', 200, 0, {},
            MootFailure("no structuredContent", kind="missing-data", reply_keys=("result",), reply_types=("dict",),
                        has_result=True), 5, id="missing-content",
        ),
        pytest.param(
            b'{"result":{"isError":false,"structuredContent":[1,2]}}', 200, 0, {},
            MootFailure("no structuredContent", kind="missing-data", reply_keys=("result",), reply_types=("dict",),
                        has_result=True, has_is_error=True, has_structured_content=True), 5, id="non-dict-content",
        ),
        pytest.param(
            b'{"z":"private-reply-value","id":42,"result":{"isError":true,"content":'
            b'[{"type":"text","text":"private-error-text"}],"structuredContent":"private-fact-text"}}',
            200, 0, {"caller": "retire"},
            MootFailure("private-error-text", kind="error", caller="retire", reply_keys=("id", "result", "z"),
                        reply_types=("int", "dict", "str"), has_result=True, has_is_error=True,
                        has_structured_content=True), 5, id="capture-private-values",
        ),
        pytest.param(
            b'{"jsonrpc":"2.0","id":1,"result":{"isError":true,"content":[{"type":"text","text":'
            b'"The target fact is not available to this caller"}],'
            b'"structuredContent":{"code":"invalid_argument","retryable":false}}}',
            200, 0, {"caller": "retire"},
            MootFailure("The target fact is not available to this caller", kind="error", caller="retire",
                        reply_keys=("id", "jsonrpc", "result"), reply_types=("int", "str", "dict"),
                        has_result=True, has_is_error=True, has_structured_content=True), 5,
            id="retire-not-available-after-timeout",
        ),
    ],
)
def test_moot_call(response, status, delay, kwargs, expected, sent_timeout):
    net = FakeNet(FakeClock())
    net.route("POST", "http://127.0.0.1:4242", response, status=status, delay=delay)

    answer = moot_call(net, "search", {"query": "private-argument"}, **kwargs)
    assert answer == expected
    if isinstance(answer, MootFailure):
        shape = (answer.kind, answer.caller, answer.reply_keys, answer.reply_types, answer.has_result,
                 answer.has_is_error, answer.has_structured_content)
        for secret in ("private-argument", "private-reply-value", "private-error-text", "private-fact-text"):
            assert secret not in str(shape)
    method, url, body, headers, timeout = net.requests[0]
    assert method == "POST"
    assert url == "http://127.0.0.1:4242"
    assert json.loads(body) == {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "search", "arguments": {"query": "private-argument"}},
    }
    assert timeout == sent_timeout


def test_moot_call_empty_network_error():
    class EmptyErrorNet(Net):
        def _request(self, method, url, body, timeout, headers):
            raise NetworkError("")

    assert moot_call(EmptyErrorNet(), "search", {}) == MootFailure("network error", kind="error")


def test_runtime_ports_moot_call_default():
    assert next(field for field in fields(RuntimePorts) if field.name == "moot_call").default is moot_call
