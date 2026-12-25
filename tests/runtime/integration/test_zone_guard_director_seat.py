# codechi:test rit
import json
import shlex
from pathlib import Path

import pytest

from test_zone_guard_run_hook import director_team, director_user_ports, run_hook, user_ports


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("tool,tool_input,expected", [
    pytest.param("Read", {}, 0, id="read"),
    pytest.param("Glob", {}, 0, id="glob"),
    pytest.param("Grep", {}, 0, id="grep"),
    pytest.param("ToolSearch", {}, 0, id="tool-search"),
    pytest.param("TaskList", {}, 0, id="tasklist"),
    pytest.param("mcp__ccting__explore", {}, 0, id="ting-explore"),
    pytest.param("mcp__plugin_mootx01_memory__moot_memory_search", {}, 0, id="memory-search"),
    pytest.param("mcp__plugin_mootx01_memory__moot_write_journal", {}, 0, id="write-journal"),
    pytest.param("mcp__plugin_mootx01_memory__moot_file_fact", {}, 0, id="file-fact"),
    pytest.param("mcp__plugin_mootx01_memory__moot_retire_fact", {}, 0, id="retire-fact"),
    pytest.param("mcp__plugin_mootx01_memory__moot_file_memory", {}, 0, id="file-memory"),
    pytest.param("Bash", {"command": "codeteam2 status"}, 0, id="status"),
    pytest.param("Bash", {"command": "codeteam-question {manifest} list"}, 0, id="question"),
    pytest.param("Bash", {"command": 'codeteam2 say {manifest} general Director-Dan STATUS Orc-Dan "all clear"'}, 0, id="say-orc"),
    pytest.param("Bash", {"command": 'codeteam2 say {manifest} general Director-Dan STATUS Designer-Dan "all clear"'}, 0, id="say-designer"),
    pytest.param("Bash", {"command": 'codeteam2 say {manifest} general Director-Dan STATUS Bob "all clear"'}, 0, id="say-bob"),
    pytest.param("Bash", {"command": 'codeteam2 say {manifest} general Director-Dan STATUS creator "all clear"'}, 0, id="say-creator"),
    pytest.param("Bash", {"command": "codeteam2 say {manifest} reports Director-Dan REPORT today.md 'My report'"}, 0, id="report"),
    pytest.param("Bash", {"command": "ls"}, 2, id="ls"),
    pytest.param("Bash", {"command": "codeteam2 status; rm x"}, 2, id="chained-rm"),
    pytest.param("Bash", {"command": "codeteam2 status > out.txt"}, 2, id="redirect"),
    pytest.param("Bash", {"command": 'codeteam2 say {manifest} general Director-Dan STATUS Coord-hooks "all clear"'}, 2, id="say-coordinator"),
    pytest.param("Bash", {"command": r"codeteam2 status $'\'' ; touch x"}, 2, id="unreadable"),
    pytest.param("Bash", {"command": 'codeteam2 status "$(codeteam2 status >zz)"'}, 2, id="substitution-redirect"),
    pytest.param("Bash", {"command": "codeteam2 status <<EOF\n$(codeteam2 status >zz)\nEOF"}, 2, id="heredoc-redirect"),
    pytest.param("Bash", {"command": "CODETEAM_SESSION=codeteam codeteam-question {manifest} ask --id x --problem y"}, 2, id="prefix-spoof"),
    pytest.param("Bash", {"command": "CODETEAM_SESSION=codeteam; codeteam-question {manifest} list"}, 2, id="assignment-spoof"),
    pytest.param("Bash", {"command": 'codeteam2 say {manifest} Peer Director-Dan STATUS Orc-Dan "all clear"'}, 2, id="say-external-channel"),
    pytest.param("Bash", {"command": "codeteam2 status \"$(touch x $'a\\'b')\""}, 2, id="nested-unreadable"),
    pytest.param("Bash", {"command": 'codeteam2 status "$(case x in x) rm victim;; esac)"'}, 2, id="nested-case"),
    pytest.param("Bash", {"command": 'codeteam2 status "<<EOF"\ntouch x\nEOF'}, 2, id="quoted-heredoc"),
    pytest.param("Edit", {"file_path": "{file}"}, 2, id="edit"),
    pytest.param("Write", {"file_path": "{file}"}, 2, id="write"),
    pytest.param("MultiEdit", {"file_path": "{file}"}, 2, id="multi-edit"),
    pytest.param("NotebookEdit", {"notebook_path": "{file}"}, 2, id="notebook-edit"),
    pytest.param("Agent", {"prompt": "x", "description": "x"}, 2, id="agent"),
    pytest.param("Task", {"prompt": "x", "description": "x"}, 2, id="task"),
    pytest.param("WebFetch", {}, 2, id="webfetch"),
    pytest.param("Bash", {"command": "codeteam2 say {manifest} reports Director-Dan REPORT ../other.md 'My report'"}, 2, id="outside"),
    pytest.param("Bash", {"command": "codeteam2 say {manifest} general Director-Dan REPORT today.md 'My report'"}, 2, id="report-other-channel"),
])
def test_pretool_director_seat(tmp_path, tool, tool_input, expected):
    repo, manifest, env = director_team(tmp_path, "Director-Dan")
    tool_input = {key: value.format(manifest=shlex.quote(str(manifest)), file=str(repo / "x"))
                  for key, value in tool_input.items()}
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(repo)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, configure=director_user_ports)
    assert result.returncode == expected
    if expected == 2:
        assert "a Director seat is read-only" in result.stderr


@pytest.mark.parametrize("session,tool,tool_input,expected,mentions_manifest", [
    pytest.param("Director-Dan", "Edit", {"file_path": "{file}"}, 2, True, id="director-edit"),
    pytest.param("Director-Dan", "Bash", {"command": "codeteam2 status"}, 2, True, id="director-bash"),
    pytest.param("Director-Dan", "Agent", {"prompt": "x", "description": "x"}, 2, True, id="director-agent"),
    pytest.param("Director-Dan", "NewWriteTool", {}, 2, True, id="director-unknown-tool"),
    pytest.param("Director-Dan", None, {}, 2, True, id="director-no-tool-name"),
    pytest.param("Director-Dan", "Read", {}, 0, None, id="director-read"),
    pytest.param("Director-Dan", "Glob", {}, 0, None, id="director-glob"),
    pytest.param("Director-Dan", "Grep", {}, 0, None, id="director-grep"),
    pytest.param("Director-Dan", "ToolSearch", {}, 2, True, id="director-toolsearch"),
    pytest.param("Director-Dan", "TaskCreate", {}, 0, None, id="director-taskcreate"),
    pytest.param("Director-Dan", "TaskUpdate", {}, 0, None, id="director-taskupdate"),
    pytest.param("Director-Dan", "TaskList", {}, 0, None, id="director-tasklist"),
    pytest.param("Director-Dan", "TaskGet", {}, 0, None, id="director-taskget"),
    pytest.param("Director-Dan", "mcp__ccting__explore", {}, 2, True, id="director-ccting-explore"),
    pytest.param("Director-Dan", "mcp__plugin_mootx01_memory__moot_memory_search", {}, 2, True, id="director-memory-search"),
    pytest.param("Director-Dan", "mcp__plugin_mootx01_memory__moot_write_journal", {}, 2, True, id="director-write-journal"),
    pytest.param("orc", "Edit", {"file_path": "{file}"}, None, False, id="orchestrator-edit"),
    pytest.param("orc", "Bash", {"command": "parallel ls ::: a"}, None, False, id="orchestrator-parallel"),
    pytest.param("Widget", "Edit", {"file_path": "{file}"}, None, False, id="lane-edit"),
])
def test_pretool_manifest_fault(tmp_path, session, tool, tool_input, expected, mentions_manifest):
    repo, manifest, env = director_team(tmp_path, session)
    manifest.unlink()
    tool_input = {key: value.format(file=str(repo / "x")) for key, value in tool_input.items()}
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(repo)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, configure=user_ports)
    if expected is not None:
        assert result.returncode == expected
    if mentions_manifest is not None:
        assert (str(manifest) in result.stderr) is mentions_manifest


@pytest.mark.parametrize("tool,policy_allows,expected,text", [
    pytest.param("mcp__plugin_mootx01_memory__moot_file_fact", False, 2, "is a MOOT repo tool", id="fact-policy-refuses"),
    pytest.param("mcp__plugin_mootx01_memory__moot_file_fact", True, 0, None, id="fact-policy-allows"),
    pytest.param("mcp__plugin_mootx01_memory__moot_write_journal", False, 2, "is a MOOT repo tool", id="journal-policy-refuses"),
    pytest.param("mcp__plugin_mootx01_memory__moot_file_memory", False, 0, None, id="file-memory-skips-check"),
])
def test_pretool_director_memory_check(tmp_path, tool, policy_allows, expected, text):
    repo, _, env = director_team(tmp_path, "Director-Dan")
    payload = {"tool_name": tool, "tool_input": {}, "cwd": str(repo)}

    def configure(ctx):
        user_ports(ctx)
        ctx.ports.memory_check = lambda *args, **kwargs: None if policy_allows else "refused by policy"

    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, configure=configure)
    assert result.returncode == expected
    assert "a Director seat is read-only" not in result.stderr
    if text is None:
        assert result.stderr == ""
    else:
        assert text in result.stderr


@pytest.mark.parametrize("session,tool,tool_input,expected,text", [
    pytest.param("Kong-X", "Agent", {"prompt": "x", "description": "x"}, 0, None, id="staff-agent"),
    pytest.param("Kong-X", "Task", {"prompt": "x", "description": "x"}, 0, None, id="staff-task"),
    pytest.param("Kong-X", "mcp__plugin_mootx01_memory__moot_file_memory", {}, 2, "is a MOOT repo tool", id="staff-memory"),
    pytest.param("Widget", "Agent", {"prompt": "x", "description": "x"}, 0, None, id="lane-agent"),
])
def test_pretool_other_seats(tmp_path, session, tool, tool_input, expected, text):
    repo, _, env = director_team(tmp_path, session)
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(repo)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, configure=user_ports)
    assert result.returncode == expected
    assert "a Director seat is read-only" not in result.stderr
    if text is None:
        assert result.stderr == ""
    else:
        assert text in result.stderr
