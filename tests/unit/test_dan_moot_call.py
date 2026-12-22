# codechi:test zut
import json

import pytest

from dan.adapters.moot.call_body import call_body
from dan.adapters.moot.moot_error import MootError
from dan.adapters.moot.read_answer import read_answer


def test_call_body():
    assert json.loads(call_body("moot_fact_search", {"query": "decision dan"})) == {
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "moot_fact_search", "arguments": {"query": "decision dan"}},
    }


@pytest.mark.parametrize(("raw", "expected", "reason"), [
    (b'{"result":{"structuredContent":{"data":{"facts":[]}}}}', {"data": {"facts": []}}, None),
    (b'not json', None, "Expecting value"),
    (b'{"error":{"message":"bad request"}}', None, "bad request"),
    (b'{"result":{"isError":true,"content":[{"type":"text","text":"fact not found"}]}}',
     None, "fact not found"),
    (b'{"result":{}}', None, "structuredContent"),
    (b'{"result":{"structuredContent":[]}}', None, "structuredContent"),
])
def test_read_answer(raw, expected, reason):
    if reason is None:
        assert read_answer(raw) == expected
    else:
        with pytest.raises(MootError) as error:
            read_answer(raw)
        assert isinstance(error.value, ValueError)
        assert reason in str(error.value)
