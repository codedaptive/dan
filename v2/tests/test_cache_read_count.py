import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import cache_read_count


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
    segments = cache_read_count.count(records, review_ask)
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
    segment, = cache_read_count.count(records, review_ask)
    assert (segment["calls"], segment["cache_read_input_tokens"]) == (2, 54)


def test_assistant_without_usage_still_counts_as_a_call(transcript):
    records = transcript('''
{"type":"user","timestamp":"2026-11-19T10:00:00Z","message":{"role":"user","content":"[codeteam] #1 REQUEST from Lead to Kong:"}}
{"type":"assistant","timestamp":"2026-11-19T10:01:00Z","message":{"id":"m1"}}
{"type":"assistant","timestamp":"2026-11-19T10:02:00Z","message":{"id":"m2","usage":{"output_tokens":4}}}
{"type":"assistant","timestamp":"2026-11-19T10:03:00Z","message":{"id":"m3","usage":{"cache_read_input_tokens":19}}}
''')
    segment, = cache_read_count.count(records, review_ask)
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

    segments = cache_read_count.count(records, after_ask)
    assert [(s["calls"], s["cache_read_input_tokens"]) for s in segments] == [(2, 12), (2, 24), (1, 17)]
    assert [s["first_line"] for s in segments[1:]] == [
        "[codeteam] #1 REQUEST from Lead to Kong:",
        "[codeteam] #3 REQUEST from Lead to Kong:",
    ]


def test_cli_day_filters_records_by_timestamp_not_file_time(tmp_path, capsys):
    project = tmp_path / "project"
    project.mkdir()
    (project / "session.jsonl").write_text('''\
{"type":"assistant","timestamp":"2026-11-18T12:00:00Z","message":{"id":"old","usage":{"cache_read_input_tokens":991}}}
{"type":"user","timestamp":"2026-11-19T12:00:00Z","message":{"role":"user","content":"[codeteam] #1 REQUEST from Lead to Kong:\\nReview alpha"}}
{"type":"assistant","timestamp":"2026-11-19T12:01:00Z","message":{"id":"one","usage":{"cache_read_input_tokens":13}}}
{"type":"assistant","timestamp":"2026-11-19T12:02:00Z","message":{"id":"two","usage":{"cache_read_input_tokens":17}}}
{"type":"assistant","timestamp":"2026-11-20T12:00:00Z","message":{"id":"new","usage":{"cache_read_input_tokens":997}}}
''')
    assert cache_read_count.main(["--day", "2026-11-19", str(project)]) == 0
    output = capsys.readouterr().out.replace(",", "")
    assert "session" in output
    assert "30" in output
    assert "991" not in output
    assert "997" not in output
    assert "1021" not in output


def _cli_rows(project, argv, capsys):
    assert cache_read_count.main(argv + [str(project)]) == 0
    return [line for line in capsys.readouterr().out.splitlines() if line.startswith("| 2026") or "(lead-in)" in line]


def test_cli_marks_landing_review_asks_wrapped_or_bundled_and_nothing_else(tmp_path, capsys):
    project = tmp_path / "kong"
    project.mkdir()
    (project / "s.jsonl").write_text('''\
{"type":"assistant","timestamp":"2026-11-19T12:00:00Z","message":{"id":"a","usage":{"cache_read_input_tokens":2}}}
{"type":"user","timestamp":"2026-11-19T12:01:00Z","message":{"role":"user","content":"\\n\\n<pasted_content id=\\"e18f\\">\\n[codeteam] #5443 REQUEST from codeteam to Kong:\\nStage 3 review before landing: wo-a (zone cli)"}}
{"type":"assistant","timestamp":"2026-11-19T12:02:00Z","message":{"id":"b","usage":{"cache_read_input_tokens":3}}}
{"type":"user","timestamp":"2026-11-19T12:03:00Z","message":{"role":"user","content":"[codeteam] #5455 REQUEST from Orc-Codeteam-jj to Kong:\\nStage 3 review before landing: not from the tool"}}
{"type":"user","timestamp":"2026-11-19T12:04:00Z","message":{"role":"user","content":"[codeteam] #5953 NOTE from codeteam to Kong:\\nReview after landing (1 feature): a note"}}
{"type":"assistant","timestamp":"2026-11-19T12:05:00Z","message":{"id":"c","usage":{"cache_read_input_tokens":5}}}
{"type":"user","timestamp":"2026-11-19T12:06:00Z","message":{"role":"user","content":"[codeteam] 2 messages for you, oldest first:\\n\\n#5503 REQUEST from codeteam to Nagatha:\\nReview after landing (1 feature): x"}}
{"type":"assistant","timestamp":"2026-11-19T12:07:00Z","message":{"id":"d","usage":{"cache_read_input_tokens":7}}}
''')
    assert _cli_rows(project, ["--day", "2026-11-19"], capsys) == [
        "| - | (lead-in) | 1 | 2 | 2 |",
        "| 2026-11-19T12:01:00Z | [codeteam] #5443 REQUEST from codeteam to Kong: | 2 | 8 | 4 |",
        "| 2026-11-19T12:06:00Z | [codeteam] 2 messages for you, oldest first: | 1 | 7 | 7 |",
    ]


def test_cli_after_rule_takes_the_prompt_after_claude_codes_clear_record(tmp_path, capsys):
    project = tmp_path / "kong"
    project.mkdir()
    (project / "s.jsonl").write_text('''\
{"type":"user","timestamp":"2026-11-19T12:00:00Z","message":{"role":"user","content":"<command-name>/clear</command-name>\\n            <command-message>clear</command-message>\\n            <command-args></command-args>"}}
{"type":"assistant","timestamp":"2026-11-19T12:00:30Z","message":{"id":"a","usage":{"cache_read_input_tokens":2}}}
{"type":"user","timestamp":"2026-11-19T12:01:00Z","message":{"role":"user","content":"[codeteam] #7 REQUEST from codeteam to Kong:\\nanything"}}
{"type":"assistant","timestamp":"2026-11-19T12:02:00Z","message":{"id":"b","usage":{"cache_read_input_tokens":3}}}
{"type":"user","timestamp":"2026-11-19T12:03:00Z","message":{"role":"user","content":"[codeteam] #8 REQUEST from codeteam to Kong:\\nStage 3 review before landing: no clear before it"}}
{"type":"assistant","timestamp":"2026-11-19T12:04:00Z","message":{"id":"c","usage":{"cache_read_input_tokens":5}}}
''')
    assert _cli_rows(project, ["--day", "2026-11-19", "--after"], capsys) == [
        "| - | (lead-in) | 1 | 2 | 2 |",
        "| 2026-11-19T12:01:00Z | [codeteam] #7 REQUEST from codeteam to Kong: | 2 | 8 | 4 |",
    ]
