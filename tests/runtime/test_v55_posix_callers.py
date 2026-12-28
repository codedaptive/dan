# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.model.process import Result
from dan.runtime.api_resume.activity import _lane_process


@pytest.mark.parametrize("argv,duration,expected", [
    pytest.param(["claude", "--session-id", "session-one"], 60, True, id="live-match"),
    pytest.param(["claude", "--session-id", "session-two"], 60, False, id="other-session"),
    pytest.param(["claude", "--session-id", "session-one"], 0, False, id="exited-match"),
    pytest.param(None, 60, False, id="no-processes"),
])
def test_session_live(runtime_session, argv, duration, expected):
    proc = runtime_session.ports.proc
    proc.programs["claude"] = lambda call: (duration, Result(0))
    if argv is not None:
        proc.spawn_detached(argv, cwd="/home/team")
    assert runtime_session.session_live("session-one") is expected


@pytest.mark.parametrize("argvs,duration,expected", [
    pytest.param([["claude", "/home/team/launch/lane.sh"]], 60, True, id="live-script"),
    pytest.param([["claude", "--append-system-prompt-file", "/home/team/roles/lane.md"]],
                 60, True, id="live-role"),
    pytest.param([["claude", "/home/team/launch/other.sh"],
                  ["claude", "--append-system-prompt-file", "/home/team/roles/other.md"]],
                 60, False, id="other-lane"),
    pytest.param([["claude", "/home/team/launch/lane.sh"]], 0, False, id="exited-match"),
])
def test_lane_process(runtime_session, argvs, duration, expected):
    proc = runtime_session.ports.proc
    proc.programs["claude"] = lambda call: (duration, Result(0))
    for argv in argvs:
        proc.spawn_detached(argv, cwd="/home/team")
    team = SimpleNamespace(home=Path("/home/team"))
    assert _lane_process(runtime_session.ports, team, "lane") is expected

