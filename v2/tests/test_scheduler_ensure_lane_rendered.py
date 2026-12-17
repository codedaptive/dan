# codechi:test rit
from types import SimpleNamespace

import pytest
from dan.model.team import Session
from dan.scheduler.runtime import Runtime
from dan.testing import scheduler as loop


@pytest.mark.parametrize(
    "cwd_has_claude,lane_has_claude,expected_renders",
    [
        pytest.param(False, True, 1, id="cwd-missing-lane-present"),
        pytest.param(True, False, 0, id="cwd-present-lane-missing"),
    ],
)
def test_ensure_lane_rendered_uses_session_cwd(tmp_path, cwd_has_claude, lane_has_claude, expected_renders):
    cwd = tmp_path / "cwd"
    lane = tmp_path / "lane"
    loop.files.ensure_folder(cwd)
    loop.files.ensure_folder(lane)
    if cwd_has_claude:
        loop.files.ensure_folder(cwd / ".claude")
    if lane_has_claude:
        loop.files.ensure_folder(lane / ".claude")
    renders, logs = [], []
    team = SimpleNamespace(render_roles=lambda: renders.append(1))
    runtime = SimpleNamespace(files=loop.files, team=team, log=logs.append)
    session = Session(key="a", display="Coord-a", kind="lane", agent="a", cwd=cwd)

    Runtime.ensure_lane_rendered(runtime, session)

    assert len(renders) == expected_renders
    assert len(logs) == expected_renders
    if expected_renders:
        assert "Coord-a" in logs[0]
