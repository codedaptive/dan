# codechi:test zut
from dan.transcripts.window import _line_state, parse_window


RAW = b'{"type":"system","subtype":"turn_duration"}' + b"\r" + b'{"type":"assistant"}'


def test_line_state():
    assert _line_state(RAW) == "in-turn"


def test_parse_window():
    assert parse_window(RAW + b"\n", 7, len(RAW) + 1, 1000)["state"] == "in-turn"
