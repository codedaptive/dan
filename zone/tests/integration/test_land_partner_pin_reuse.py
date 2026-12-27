# codechi:test zit
import json
from pathlib import Path

import pytest

from dan.landing.checks.command import tool_check
from test_landing_sets_held import make_held_set_case, standin_ting


@pytest.mark.parametrize("case,reach,ting_exit,expected", [
    pytest.param("held_partner_rewritten", False, 0, 0, id="same-patch"),
    pytest.param("held_partner_rewritten_unrelated", False, 0, 0, id="unrelated-move"),
    pytest.param("held_partner_rewritten_shared", False, 0, 2, id="shared-input"),
    pytest.param("held_partner_rewritten_unrelated", True, 0, 2, id="ting-reach"),
    pytest.param("held_partner_rewritten_unrelated", False, 1, 2, id="ting-unreadable"),
])
def test_tool_check_rewritten_partner(tmp_path, monkeypatch, capsys, case, reach, ting_exit, expected):
    ports, team, _, _, app, _, wo, marker = make_held_set_case(
        tmp_path, monkeypatch, case, Path(__file__).resolve().parents[3] / "bin")
    answer = json.dumps({"affectedTests": ["app/file"], "staleFiles": [],
                         "completeness": {"complete": True, "reasons": []}})
    standin_ting(tmp_path, ports, {"app/file": answer} if reach else None, ting_exit)
    capsys.readouterr()
    result = tool_check(ports, team, app, wo, [])
    output = capsys.readouterr().out
    assert result == expected
    assert ("is not on its landing set's merge" in output) is (expected == 2)
    if expected == 2:
        assert not marker.exists()
        assert not (team.dir / "checks/APP.jsonl").exists()
    else:
        assert marker.exists()
        assert (team.dir / "checks/APP.jsonl").exists()
