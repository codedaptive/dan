# codechi:test zut
import pytest

from dan.transcripts.tail import parse_lines, tail_lines


@pytest.mark.parametrize("data,expected", [
    pytest.param(b"", [], id="empty"),
    pytest.param(b"a\n", ["a"], id="trailing-newline"),
    pytest.param(b"a\r\nb\r\n", ["a", "b"], id="crlf"),
    pytest.param(b'{"a":1}\r{"b":2}', ['{"a":1}', '{"b":2}'], id="lone-cr"),
    pytest.param(b"a\r\r\nb", ["a", "", "b"], id="cr-then-crlf"),
    pytest.param(b"a\n\nb", ["a", "", "b"], id="blank-line"),
    pytest.param('{"a": "x\N{LINE SEPARATOR}y"}\n'.encode(), ['{"a": "x\N{LINE SEPARATOR}y"}'], id="raw-u2028"),
    pytest.param('{"a": "x\x85y"}\n'.encode(), ['{"a": "x\x85y"}'], id="raw-u0085"),
    pytest.param(b"a\x0bb", ["a\x0bb"], id="vertical-tab"),
    pytest.param(b"a\x0cb", ["a\x0cb"], id="form-feed"),
])
def test_tail_lines(data, expected):
    assert tail_lines(data) == expected


@pytest.mark.parametrize("chunk,expected", [
    pytest.param('{"a": 1}\r\n{"b": "x\N{LINE SEPARATOR}y"}\n',
                 [{"a": 1}, {"b": "x\N{LINE SEPARATOR}y"}], id="str-raw-u2028"),
    pytest.param(b'{"a": 1}\n{"b": 2}', [{"a": 1}, {"b": 2}], id="bytes"),
    pytest.param('{"a": 1}\r{"b": 2}', [{"a": 1}, {"b": 2}], id="str-lone-cr"),
    pytest.param("", [], id="empty-str"),
])
def test_parse_lines(chunk, expected):
    assert parse_lines(chunk) == expected
