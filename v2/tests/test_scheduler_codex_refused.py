# codechi:test zit
import pytest

from dan.scheduler.codex_plugin_root import codex_plugin_root
from dan.scheduler.seat_turn import seat_turn


@pytest.mark.parametrize("function,context", [
    pytest.param(seat_turn, {"sid": "T"}, id="seat-turn"),
    pytest.param(codex_plugin_root, None, id="plugin-root"),
])
def test_codex_home_unset(scenario, function, context):
    team, _, _, rt = scenario
    team.data.manifest["lanes"] = [{"name": "a", "harness": "codex"}]
    rt.files.ensure_folder(team.dir / "launch")
    rt.files.write_text(team.dir / "launch" / "a.sh", "")
    assert function(rt, team.session("a"), context) is None
