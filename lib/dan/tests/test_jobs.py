# codechi:test zut
import pytest

from dan.model.errors import TextError
from dan.model.files import record_text
from dan.model.jobs import PREFIX, herdr_label


def test_server_labels():
    assert herdr_label("a_b/é") == f"{PREFIX}.codeteam2.herdr.a_5fb_2f_c3_a9"
    assert herdr_label("a/b") != herdr_label("a_2fb")


@pytest.mark.parametrize("data,errors,expected", [
    pytest.param(b"plain\nline", "strict", "plain\nline", id="plain"),
    pytest.param(b"", "strict", "", id="empty"),
    pytest.param(b"a\r\nb", "strict", "a\nb", id="crlf"),
    pytest.param(b"a\rb", "strict", "a\nb", id="cr"),
    pytest.param(b"a\r\r\nb", "strict", "a\n\nb", id="cr-crlf"),
    pytest.param(b"x\xffy", "replace", "x�y", id="replace"),
    pytest.param(b"x\xffy", "ignore", "xy", id="ignore"),
])
def test_record_text(data, errors, expected):
    assert record_text(data, errors) == expected


def test_record_text_strict_error():
    with pytest.raises(TextError):
        record_text(b"\xff", "strict")
