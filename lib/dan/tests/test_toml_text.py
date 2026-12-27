# codechi:test zut
from datetime import datetime
import tomllib

import pytest

from dan.manifest.toml_text import toml_text


SEAT = {
    "developer_instructions": 'line one\nquote " back \\ tab\t',
    "plugins": {"ccdan@dan-toy": {"enabled": True}},
}


@pytest.mark.parametrize(
    "table,error_key,header",
    [
        pytest.param(SEAT, None, '[plugins."ccdan@dan-toy"]', id="seat-profile"),
        pytest.param({"projects": {"/home/fixture/a b": {"trust_level": "trusted"}}}, None, None, id="trust-entry"),
        pytest.param({"harness": {"claude_code": True, "codex": {"path": "/opt/homebrew/bin/codex", "version": "0.179.0"}}}, None, None, id="install-record"),
        pytest.param({}, None, None, id="empty"),
        pytest.param({"greeting": "こんにちは ☃", "café": {"text": "naïve"}}, None, None, id="unicode"),
        pytest.param({"outer": {"bad_int": 1}}, "bad_int", None, id="refuse-int"),
        pytest.param({"outer": {"bad_float": 1.5}}, "bad_float", None, id="refuse-float"),
        pytest.param({"outer": {"bad_list": []}}, "bad_list", None, id="refuse-list"),
        pytest.param({"outer": {"bad_none": None}}, "bad_none", None, id="refuse-none"),
        pytest.param({"outer": {"bad_datetime": datetime(2026, 1, 2)}}, "bad_datetime", None, id="refuse-datetime"),
        pytest.param({"outer": {42: "value"}}, "outer", None, id="refuse-non-string-key"),
    ],
)
def test_toml_text(table, error_key, header):
    if error_key is not None:
        with pytest.raises(ValueError) as exc:
            toml_text(table)
        assert error_key in str(exc.value)
        return
    text = toml_text(table)
    assert tomllib.loads(text) == table
    if header is not None:
        assert header in text.splitlines()
        assert "enabled = true" in text.splitlines()
