import json
import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from count_segments import count

pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only")


@pytest.fixture
def transcript(tmp_path):
    def load(text):
        path = tmp_path / "session.jsonl"
        path.write_text(text.strip() + "\n")
        return [json.loads(line) for line in path.read_text().splitlines()]
    return load


def review_ask(record):
    return (record.get("type") == "user"
            and isinstance(record.get("message", {}).get("content"), str)
            and record["message"]["content"].startswith("[codeteam] #")
            and " REQUEST " in record["message"]["content"])


def test_segments_have_lead_in_and_ask_timestamp_and_first_line(transcript):
    records = transcript('''
{"type":"assistant","timestamp":"2026-11-19T09:00:00Z","message":{"id":"m0","usage":{"cache_read_input_tokens":7}}}
{"type":"user","timestamp":"2026-11-19T10:00:00Z","message":{"role":"user","content":"[codeteam] #1 REQUEST from Lead to Kong:\\nReview alpha"}}
{"type":"assistant","timestamp":"2026-11-19T10:01:00Z","message":{"id":"m1","usage":{"cache_read_input_tokens":11}}}
{"type":"user","timestamp":"2026-11-19T10:02:00Z","message":{"role":"user","content":"ordinary follow-up"}}
{"type":"user","timestamp":"2026-11-19T11:00:00Z","message":{"role":"user","content":"[codeteam] #2 REQUEST from Lead to Kong:\\nReview beta"}}
{"type":"assistant","timestamp":"2026-11-19T11:01:00Z","message":{"id":"m2","usage":{"cache_read_input_tokens":23}}}
''')
    segments = count(records, review_ask)
    assert len(segments) == 3
    assert segments[0]["lead_in"] is True
    assert (segments[0]["calls"], segments[0]["cache_read_input_tokens"]) == (1, 7)
    assert [(s["timestamp"], s["first_line"], s["calls"], s["cache_read_input_tokens"]) for s in segments[1:]] == [
        ("2026-11-19T10:00:00Z", "[codeteam] #1 REQUEST from Lead to Kong:", 1, 11),
        ("2026-11-19T11:00:00Z", "[codeteam] #2 REQUEST from Lead to Kong:", 1, 23),
    ]
    assert all(not s["lead_in"] for s in segments[1:])


def test_duplicate_assistant_message_ids_count_once(transcript):
    records = transcript('''
{"type":"user","timestamp":"2026-11-19T10:00:00Z","message":{"role":"user","content":"[codeteam] #1 REQUEST from Lead to Kong:"}}
{"type":"assistant","timestamp":"2026-11-19T10:01:00Z","message":{"id":"m1","content":[{"type":"text","text":"one"}],"usage":{"cache_read_input_tokens":41}}}
{"type":"assistant","timestamp":"2026-11-19T10:01:00Z","message":{"id":"m1","content":[{"type":"tool_use","id":"tool1","name":"Read","input":{}}],"usage":{"cache_read_input_tokens":41}}}
{"type":"assistant","timestamp":"2026-11-19T10:02:00Z","message":{"id":"m2","usage":{"cache_read_input_tokens":13}}}
''')
    segment, = count(records, review_ask)
    assert (segment["calls"], segment["cache_read_input_tokens"]) == (2, 54)


def test_assistant_without_usage_still_counts_as_a_call(transcript):
    records = transcript('''
{"type":"user","timestamp":"2026-11-19T10:00:00Z","message":{"role":"user","content":"[codeteam] #1 REQUEST from Lead to Kong:"}}
{"type":"assistant","timestamp":"2026-11-19T10:01:00Z","message":{"id":"m1"}}
{"type":"assistant","timestamp":"2026-11-19T10:02:00Z","message":{"id":"m2","usage":{"output_tokens":4}}}
{"type":"assistant","timestamp":"2026-11-19T10:03:00Z","message":{"id":"m3","usage":{"cache_read_input_tokens":19}}}
''')
    segment, = count(records, review_ask)
    assert (segment["calls"], segment["cache_read_input_tokens"]) == (3, 19)


def test_after_clear_segments_start_at_next_codeteam_prompt(transcript):
    records = transcript('''
{"type":"assistant","timestamp":"2026-11-19T09:00:00Z","message":{"id":"m0","usage":{"cache_read_input_tokens":5}}}
{"type":"user","timestamp":"2026-11-19T09:01:00Z","message":{"role":"user","content":"/clear"}}
{"type":"user","timestamp":"2026-11-19T09:02:00Z","message":{"role":"user","content":"not a delivery"}}
{"type":"assistant","timestamp":"2026-11-19T09:03:00Z","message":{"id":"m1","usage":{"cache_read_input_tokens":7}}}
{"type":"user","timestamp":"2026-11-19T09:04:00Z","message":{"role":"user","content":"[codeteam] #1 REQUEST from Lead to Kong:\\nReview alpha"}}
{"type":"assistant","timestamp":"2026-11-19T09:05:00Z","message":{"id":"m2","usage":{"cache_read_input_tokens":11}}}
{"type":"user","timestamp":"2026-11-19T09:06:00Z","message":{"role":"user","content":"[codeteam] #2 NOTE from Lead to Kong:"}}
{"type":"assistant","timestamp":"2026-11-19T09:07:00Z","message":{"id":"m3","usage":{"cache_read_input_tokens":13}}}
{"type":"user","timestamp":"2026-11-19T09:08:00Z","message":{"role":"user","content":"/clear"}}
{"type":"user","timestamp":"2026-11-19T09:09:00Z","message":{"role":"user","content":"[codeteam] #3 REQUEST from Lead to Kong:\\nReview beta"}}
{"type":"assistant","timestamp":"2026-11-19T09:10:00Z","message":{"id":"m4","usage":{"cache_read_input_tokens":17}}}
''')
    cleared = False

    def after_ask(record):
        nonlocal cleared
        content = record.get("message", {}).get("content")
        if record.get("type") != "user" or not isinstance(content, str):
            return False
        if content == "/clear":
            cleared = True
            return False
        if cleared and content.startswith("[codeteam]"):
            cleared = False
            return True
        return False

    segments = count(records, after_ask)
    assert [(s["calls"], s["cache_read_input_tokens"]) for s in segments] == [(2, 12), (2, 24), (1, 17)]
    assert [s["first_line"] for s in segments[1:]] == [
        "[codeteam] #1 REQUEST from Lead to Kong:",
        "[codeteam] #3 REQUEST from Lead to Kong:",
    ]


