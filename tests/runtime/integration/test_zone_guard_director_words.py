# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("lane,manifest,expected", [
    pytest.param("Director-Dan", {"assistants": [{"name": "Director-Dan", "agent": "director"}]}, "director", id="director"),
    pytest.param("Nagatha", {"assistants": [{"name": "Nagatha", "agent": "integration-builder"}]}, "integration-builder", id="integrator"),
    pytest.param("", {"assistants": [{"name": "Director-Dan", "agent": "director"}]}, "", id="empty-lane"),
    pytest.param("Director-Dan", None, "", id="read-error"),
    pytest.param("Director-Dan", {"assistants": "x"}, "", id="assistants-not-list"),
    pytest.param("Director-Dan", {"assistants": [{"name": "Nagatha", "agent": "integration-builder"}]}, "", id="no-match"),
    pytest.param("Director-Dan", {"assistants": ["Director-Dan"]}, "", id="entry-not-table"),
])
def test_seat_agent(lane, manifest, expected):
    from dan.hooks.zone_guard.seat_agent import seat_agent

    def read_manifest(path, binary=False):
        if manifest is None:
            raise OSError("unavailable")
        return manifest

    ctx = SimpleNamespace(LANE=lane, manifest="/t/team.toml",
                          ports=SimpleNamespace(files=SimpleNamespace(read_manifest=read_manifest)))
    assert seat_agent(ctx) == expected


@pytest.mark.parametrize("words,expected", [
    pytest.param(["codeteam2", "status"], True, id="status"),
    pytest.param(["/abs/v2/bin/codeteam2", "status"], True, id="absolute-status"),
    pytest.param(["codeteam-question", "x"], True, id="question"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Director-Dan", "STATUS", "Orc-Dan", "text"], True, id="say-orc"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Director-Dan", "STATUS", "orc-dan", "text"], True, id="say-orc-case"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Director-Dan", "STATUS", "Orc-Dan,Bob", "text"], True, id="say-orc-bob"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Director-Dan", "STATUS", "codeteam", "text"], True, id="say-codeteam"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Director-Dan", "STATUS", "Coord-hooks", "text"], False, id="say-coordinator"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Director-Dan", "STATUS", "Orc-Dan,Coord-hooks", "text"], False, id="say-mixed"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Director-Dan", "STATUS", "all", "text"], False, id="say-all"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "link:other", "Director-Dan", "STATUS", "Orc-Dan", "text"], False, id="say-link"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "Peer", "Director-Dan", "STATUS", "Orc-Dan", "text"], False, id="say-external-channel"),
    pytest.param(["codeteam2", "say", "/t/other.toml", "general", "Director-Dan", "STATUS", "Orc-Dan", "text"], False, id="say-other-manifest"),
    pytest.param(["codeteam2", "say", "team.toml", "general", "Director-Dan", "STATUS", "Orc-Dan", "text"], True, id="say-relative-manifest"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Coord-hooks", "STATUS", "Orc-Dan", "text"], False, id="say-other-from"),
    pytest.param(["codeteam2", "--no-wake", "say", "/t/team.toml", "general", "Director-Dan", "STATUS", "Orc-Dan", "text", "--no-wake"], True, id="say-no-wake"),
    pytest.param(["codeteam2", "say", "/t/team.toml", "general", "Director-Dan", "STATUS"], False, id="say-too-short"),
    pytest.param(["codeteam2", "up"], False, id="up"),
    pytest.param(["rm", "x"], False, id="rm"),
    pytest.param(["/t/codeteam/bin/codeteam", "milestone", "/t/team.toml", "--read"], True, id="milestone-read"),
    pytest.param(["/t/codeteam/bin/codeteam", "milestone", "/t/team.toml", "--read", "--no-wake"], False, id="milestone-read-no-wake"),
    pytest.param(["/t/codeteam/bin/codeteam", "milestone", "/t/team.toml", "text"], False, id="milestone-write"),
    pytest.param(["/t/codeteam/bin/codeteam", "milestone", "/t/other.toml", "--read"], False, id="milestone-other-manifest"),
    pytest.param(["/t/codeteam/bin/codeteam", "milestone", "team.toml", "--read"], False, id="milestone-relative-manifest"),
    pytest.param(["codeteam", "milestone", "/t/team.toml", "--read"], False, id="milestone-bare-program"),
    pytest.param(["/t/other/bin/codeteam", "milestone", "/t/team.toml", "--read"], False, id="milestone-other-program"),
    pytest.param(["/t/codeteam/bin/codeteam", "milestone", "/t/team.toml", "--read", "text"], False, id="milestone-extra-arg"),
    pytest.param(["$CODETEAM_HOME/bin/codeteam", "milestone", "/t/team.toml", "--read"], False, id="milestone-shell-rewrite"),
])
def test_director_command(words, expected):
    from dan.hooks.zone_guard.director_command import director_command
    from dan.program.hooks import LocalPorts

    manifest = {"seats": {"orchestrator": "Orc-Dan", "designer": "Designer-Dan"},
                "assistants": [{"name": "Director-Dan", "agent": "director"},
                               {"name": "Peer", "agent": "repo-designer", "external": True}]}
    ctx = SimpleNamespace(LANE="Director-Dan", manifest="/t/team.toml", CT_HOME=Path("/t/codeteam"),
                          ports=SimpleNamespace(
                              is_user=LocalPorts({}).is_user,
                              files=SimpleNamespace(read_manifest=lambda path, binary=False: manifest)))
    assert director_command(ctx, words, "/t") is expected


@pytest.mark.parametrize("command,expected", [
    pytest.param('echo "a\nb" > output', "Bash", id="bash-quoted-newline-redirect"),
])
def test_director_refusal_command(command, expected):
    from dan.hooks.zone_guard.director_refusal import director_refusal

    result = director_refusal(SimpleNamespace(), "Bash", {"command": command}, "/t")
    assert result is not None
    assert expected in result


@pytest.mark.parametrize("name,expected", [
    pytest.param("TaskList", None, id="tasklist"),
    pytest.param("TaskCreate", None, id="taskcreate"),
    pytest.param("TaskUpdate", None, id="taskupdate"),
    pytest.param("TaskGet", None, id="taskget"),
    pytest.param("mcp__ccting__explore", None, id="ting-explore"),
    pytest.param("mcp__ccting__search", None, id="ting-search"),
    pytest.param("mcp__ccting__callers", None, id="ting-callers"),
    pytest.param("mcp__ccting__impact", None, id="ting-impact"),
    pytest.param("mcp__ccting__affected", None, id="ting-affected"),
    pytest.param("mcp__ccting__reindex", "Director", id="ting-reindex"),
    pytest.param("WebFetch", "WebFetch", id="webfetch"),
    pytest.param("WebSearch", "WebSearch", id="websearch"),
    pytest.param("Task", "Task", id="task"),
])
def test_director_refusal(name, expected):
    from dan.hooks.zone_guard.director_refusal import director_refusal

    result = director_refusal(SimpleNamespace(), name, {}, "/t")
    if expected is None:
        assert result is None
    else:
        assert isinstance(result, str)
        assert expected in result
