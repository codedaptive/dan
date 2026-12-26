# codechi:test rit
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os
import shlex
from pathlib import Path

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


def _configure(ctx):
    from dan.program.hooks import LocalPorts
    ctx.ports.is_user = LocalPorts({}).is_user


def _session(tmp_path, session, *, product="codeteam"):
    home = tmp_path / "home"
    team = home / "devlop/team-example"
    repo = team / "workcrews/Widget/repo-Widget"
    repo.mkdir(parents=True)
    manifest = team / "team.toml"
    manifest.write_text(
        (f'product = "{product}"\n' if product else "") +
        '[seats]\norchestrator = "Orc-Dan"\ndesigner = "Designer-Dan"\n'
        '[[lanes]]\nname = "Widget"\npath = "."\n'
        '[[assistants]]\nname = "Director-Dan"\nagent = "director"\n'
        '[[assistants]]\nname = "Nagatha"\nagent = "integration-builder"\n'
        '[[assistants]]\nname = "Designer-Dan"\nrole = "designer"\nagent = "repo-designer"\n'
        '[[assistants]]\nname = "Peer"\nagent = "repo-designer"\nexternal = true\n'
    )
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), env_name('CODETEAM_HOME'): str(home / "devlop/codeteam"),
                env_name('CODETEAM_MANIFEST'): str(manifest), env_name('CODETEAM_SESSION'): session})
    if session == "Widget":
        env.update({env_name('CODETEAM_ZONE'): ".", env_name('CODETEAM_SWT'): str(repo)})
    return home, repo, manifest, env


@pytest.mark.parametrize("tool,tool_input,expected", [
    pytest.param("Read", {}, 0, id="read"),
    pytest.param("Glob", {}, 0, id="glob"),
    pytest.param("Grep", {}, 0, id="grep"),
    pytest.param("ToolSearch", {}, 0, id="tool-search"),
    pytest.param("mcp__plugin_mootx01_memory__moot_memory_search", {}, 0, id="memory-search"),
    pytest.param("mcp__plugin_mootx01_memory__moot_write_journal", {}, 0, id="write-journal"),
    pytest.param("mcp__plugin_mootx01_memory__moot_file_fact", {}, 0, id="file-fact"),
    pytest.param("mcp__plugin_mootx01_memory__moot_retire_fact", {}, 0, id="retire-fact"),
    pytest.param("Bash", {"command": "codeteam2 status"}, 0, id="status"),
    pytest.param("Bash", {"command": "codeteam-question {manifest} list"}, 0, id="question"),
    pytest.param("Bash", {"command": 'codeteam2 say {manifest} general Director-Dan STATUS Orc-Dan "all clear"'}, 0, id="say-orc"),
    pytest.param("Bash", {"command": 'codeteam2 say {manifest} general Director-Dan STATUS Designer-Dan "all clear"'}, 0, id="say-designer"),
    pytest.param("Bash", {"command": 'codeteam2 say {manifest} general Director-Dan STATUS Bob "all clear"'}, 0, id="say-bob"),
    pytest.param("Bash", {"command": 'codeteam2 say {manifest} general Director-Dan STATUS creator "all clear"'}, 0, id="say-creator"),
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
    pytest.param("mcp__plugin_mootx01_memory__moot_file_memory", {"location": "directors/codeteam/reports/x"}, 0, id="file-memory"),
    pytest.param("mcp__plugin_mootx01_memory__moot_file_memory", {"location": "zones/hooks/x"}, 2, id="file-memory-elsewhere"),
    pytest.param("mcp__plugin_mootx01_memory__moot_file_memory", {}, 2, id="file-memory-no-location"),
    pytest.param("mcp__plugin_mootx01_memory__moot_file_memory", {"location": "directors/codeteam/reports/../x"}, 2, id="file-memory-climb"),
    pytest.param("mcp__plugin_mootx01_memory__moot_file_memory", {"location": "directors/other/reports/x"}, 2, id="file-memory-other-team"),
    pytest.param("Bash", {"command": "codeteam2 say {manifest} reports Director-Dan REPORT today.md 'My report'"}, 0, id="report"),
    pytest.param("Bash", {"command": "codeteam2 say {manifest} reports Director-Dan REPORT ../other.md 'My report'"}, 2, id="outside"),
    pytest.param("Bash", {"command": "codeteam2 say {manifest} general Director-Dan REPORT today.md 'r'"}, 2, id="report-general"),
    pytest.param("Bash", {"command": "codeteam2 say {manifest} reports Director-Dan REPORT today.txt 'r'"}, 2, id="report-txt"),
])
def test_pretool_director_seat(run_hook, tmp_path, tool, tool_input, expected):
    home, repo, manifest, env = _session(tmp_path, "Director-Dan")
    tool_input = {key: value.format(manifest=shlex.quote(str(manifest)), file=str(repo / "x"))
                  for key, value in tool_input.items()}
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(repo)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, configure=_configure)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == expected
    if expected == 2:
        assert "a Director seat is read-only" in result.stderr


def test_pretool_director_seat_no_product(run_hook, tmp_path):
    home, repo, _, env = _session(tmp_path, "Director-Dan", product=None)
    payload = {"tool_name": "mcp__plugin_mootx01_memory__moot_file_memory",
               "tool_input": {"location": "directors/codeteam/reports/x"}, "cwd": str(repo)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, configure=_configure)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == 2
    assert "a Director seat is read-only" in result.stderr


@pytest.mark.parametrize("session,tool,tool_input", [
    pytest.param("Kong-X", "Agent", {"prompt": "x", "description": "x"}, id="staff-agent"),
    pytest.param("Kong-X", "Task", {"prompt": "x", "description": "x"}, id="staff-task"),
    pytest.param("Kong-X", "mcp__plugin_mootx01_memory__moot_file_memory", {}, id="staff-memory"),
    pytest.param("Widget", "Agent", {"prompt": "x", "description": "x"}, id="lane-agent"),
])
def test_pretool_other_seats(run_hook, tmp_path, session, tool, tool_input):
    home, repo, _, env = _session(tmp_path, session)
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(repo)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, configure=_configure)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == 0
    assert result.stderr == ""
