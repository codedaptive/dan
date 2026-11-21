import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import cache_read_count

pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only")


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
    assert "project/session day: segments 1 cache read 30 per segment 30 calls 2 per call 15" in output.splitlines()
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
