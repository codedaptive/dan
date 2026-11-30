from types import SimpleNamespace

import pytest

from conftest import integration_module
from codeteam2.scheduler import Runtime
from codeteam2.team import Session

pytestmark = integration_module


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
    cwd.mkdir()
    lane.mkdir()
    if cwd_has_claude:
        (cwd / ".claude").mkdir()
    if lane_has_claude:
        (lane / ".claude").mkdir()
    renders, logs = [], []
    team = SimpleNamespace(render_roles=lambda: renders.append(1))
    runtime = SimpleNamespace(team=team, log=logs.append)
    session = Session(key="a", display="Coord-a", kind="lane", agent="a", cwd=cwd)

    Runtime.ensure_lane_rendered(runtime, session)

    assert len(renders) == expected_renders
    assert len(logs) == expected_renders
    if expected_renders:
        assert "Coord-a" in logs[0]
