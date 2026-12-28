# codechi:test zut
import pytest

from dan.model.lock_holder_pid import lock_holder_pid


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param('{"pid": 4242}', 4242, id="pid"),
        pytest.param('{"pid": 4242, "command": "x"}', 4242, id="other-fields"),
        pytest.param('{"pid": 0}', 0, id="zero"),
        pytest.param('{"pid": -1}', -1, id="negative"),
        pytest.param("", None, id="empty"),
        pytest.param("not json", None, id="invalid-json"),
        pytest.param("[1]", None, id="non-object"),
        pytest.param("{}", None, id="missing-pid"),
        pytest.param('{"pid": "4242"}', None, id="string-pid"),
        pytest.param('{"pid": true}', None, id="true-pid"),
        pytest.param('{"pid": false}', None, id="false-pid"),
        pytest.param('{"pid": 1.5}', None, id="float-pid"),
        pytest.param("[" * 100000, None, id="deep-invalid-json"),
    ],
)
def test_lock_holder_pid(text, expected):
    assert lock_holder_pid(text) == expected
