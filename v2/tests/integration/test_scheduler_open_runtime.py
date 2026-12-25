# codechi:test zit
from types import SimpleNamespace

import pytest

from codeteam2 import program
from dan.fakes.panes import FakePanes
from dan.scheduler.screen_for_seat import screen_for_seat
from dan.testing import scheduler as loop
from dan.testing.scheduler_team import FakeTeam


@pytest.mark.parametrize("key,expected_codex", [
    pytest.param("a", True, id="codex"),
    pytest.param("b", False, id="claude"),
])
def test_open_runtime_screen_for_seat(tmp_path, monkeypatch, key, expected_codex):
    team = FakeTeam(tmp_path, ["a", "b"])
    team.data = SimpleNamespace(root=tmp_path, manifest={"lanes": [
        {"name": "a", "harness": "codex"}, {"name": "b"},
    ]})
    machine = SimpleNamespace(files=loop.files, clock=loop.clock, proc=loop.machine.proc, git=loop.machine.git)
    monkeypatch.setattr(program, "machine", machine)
    monkeypatch.setattr(program, "loop_session", lambda: SimpleNamespace())
    rt = program.open_runtime(team, lambda *_: None, herdr=FakePanes(loop.clock),
                              store=loop.FakeStore(), transport=object())
    expected = rt.codex_screen if expected_codex else rt.ports.screen
    assert screen_for_seat(rt, team.session(key)) is expected
