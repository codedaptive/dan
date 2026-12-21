# codechi:test zit
import pytest

from dan.transcripts.prompts import message_text, prompt_header, prompt_names, record_prompt, typed
from dan.transcripts.record_text import interrupted
from dan.transcripts.scan import scan
from dan.transcripts.state import record_state
from dan.transcripts.tail import decoded, parse_lines, tail_lines
from dan.transcripts.turn import last_reply, turn_lines
from dan.transcripts.window import parse_window


@pytest.mark.parametrize("record, expected", [
    ({"type": "user", "isCompactSummary": True}, None),
    ({"type": "user", "message": {"content": "  <command-name>/clear"}}, "ended"),
    ({"type": "user", "message": {"content": [{"text": "<command-name>"}]}}, "in-turn"),
    ({"type": "assistant"}, "in-turn"),
    ({"type": "assistant", "isSidechain": True}, None),
    ({"type": "system", "subtype": "turn_duration", "isSidechain": True}, None),
    ({"type": "system", "subtype": "stop_hook_summary"}, "ended"),
    ({"type": "system", "subtype": "turn_duration"}, "ended"),
    ({"type": "system", "subtype": "unknown"}, None),
])
def test_record_state(record, expected):
    assert record_state(record) == expected


def test_tail_lines():
    assert tail_lines(b"\x80cut\r\n\nutf\xe2\x80\xa8last\xff") == ["cut", "", "utf", "last"]
    assert tail_lines(b"") == []


def test_decoded():
    assert list(decoded(["1", "{", "null", "{}"])) == [1, None, {}]


def test_parse_lines():
    assert parse_lines(b'\xef\xbb\xbf{"n":1}\n{bad\n[]\n2\n{}') == [{"n": 1}, {}]


def test_parse_window():
    ended = b'{"type":"system","subtype":"turn_duration"}\n'
    data = ended + b'{"type":"assistant"}'
    first = parse_window(data, 7, len(data), 100)
    assert first["state"] == "in-turn"
    assert first["records"] == [{"type": "system", "subtype": "turn_duration"}]
    assert first["next"] == len(ended)
    data += b"\n"
    second = parse_window(data[len(ended)-1:], 7, len(data), len(data)-len(ended), first)
    assert second["records"] == [{"type": "assistant"}]
    assert second["next"] == len(data)
    assert first["next"] == len(ended)


def test_scan():
    assert scan(['{"type":"user","message":{"content":"[codeteam] hi"},"timestamp":"bad"}',
                 '{"type":"system","subtype":"turn_duration"}', 'broken',
                 '{"type":"user","isCompactSummary":true}']) == ("ended", "bad", "[codeteam] hi")
    assert scan([]) == ("?", None, None)


MESSAGE = {"id": 37, "kind": "NOTE", "sender": "a+b", "recipient": "z"}


def test_prompt_header():
    assert prompt_header(MESSAGE) == "#37 NOTE from a+b to z:"


@pytest.mark.parametrize("prefix,expected", [
    ("", True), ("  [codeteam] ", True), ('<pasted_content id="x"> [codeteam] ', True),
    ("another\n", True), ("citation ", False),
])
def test_prompt_names(prefix, expected):
    assert prompt_names(prefix + "#37 NOTE from a+b to z:\nbody", MESSAGE) is expected
    assert not prompt_names(prefix + "#37 NOTE from ab to z:", MESSAGE)


def test_message_text():
    assert message_text({"message": {"content": [{"text": "a"}, 1, {"text": "b"}]}}) == "a b"


def test_record_prompt():
    text = ' <pasted_content id="one"> [codeteam] msg'
    assert record_prompt({"type": "user", "message": {"content": text}}) == text
    assert record_prompt({"type": "assistant", "message": {"content": text}}) is None


def test_typed():
    assert typed({"type": "user", "message": {"content": [{"text": "hi"}]}})
    assert not typed({"type": "user", "message": {"content": [{"type": "tool_result", "text": "hi"}]}})
    assert not typed({"type": "user", "isMeta": True, "message": {"content": "hi"}})


def test_turn_lines():
    lines = ['bad', '{"type":"user","message":{"content":"start"}}',
             '{"type":"user","isSidechain":true,"message":{"content":"other"}}']
    assert turn_lines(lines) == lines[1:]


def test_last_reply():
    assert last_reply(['{"type":"assistant","message":{"content":[{"text":"a"},{"text":"b"}]}}',
                       '{"type":"assistant","isSidechain":true,"message":{"content":"other"}}']) == "a b"


@pytest.mark.parametrize("record, expected", [
    ({"type": "user", "message": {"content": "[Request interrupted by user]"}}, True),
    ({"type": "user", "message": {"content": [{"type": "text", "text": "[Request interrupted by user for tool use]"}]}},
     True),
    ({"type": "assistant", "message": {"content": "[Request interrupted by user]"}}, False),
    ({"type": "user", "message": {"content": "go on [Request interrupted by user]"}}, False),
    ({"type": "user"}, False),
    ({}, False),
    (None, False),
])
def test_interrupted(record, expected):
    assert interrupted(record) is expected
