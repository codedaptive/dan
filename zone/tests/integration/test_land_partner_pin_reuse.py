# codechi:test zit
import json
import sys
from pathlib import Path

import pytest

from dan.landing.checks.command import tool_check
from test_landing_sets_held import make_held_set_case, standin_ting


@pytest.mark.parametrize("case,reach,ting_exit,expected", [
    pytest.param("same-patch", False, 0, 0, id="same-patch"),
    pytest.param("unrelated-move", False, 0, 0, id="unrelated-move"),
    pytest.param("held_partner_rewritten_shared", False, 0, 2, id="shared-input"),
    pytest.param("held_partner_rewritten_unrelated", True, 0, 2, id="ting-reach"),
    pytest.param("held_partner_rewritten_unrelated", False, 1, 2, id="ting-unreadable"),
    pytest.param("held_partner_moved_back", False, 0, 2, id="moved-back"),
    pytest.param("held_partner_dropped_input", False, 0, 2, id="dropped-input"),
])
def test_tool_check_rewritten_partner(tmp_path, monkeypatch, capsys, case, reach, ting_exit, expected):
    reuse = case in ("same-patch", "unrelated-move")
    ports, team, git, _, app, web, wo, marker = make_held_set_case(
        tmp_path, monkeypatch, "on_full_merge" if reuse else case, Path(__file__).resolve().parents[3] / "bin")
    answer = json.dumps({"affectedTests": ["app/file"], "staleFiles": [],
                         "completeness": {"complete": True, "reasons": []}})
    standin_ting(tmp_path, ports, {"app/file": answer} if reach else None, ting_exit)
    if reuse:
        rules = tmp_path / "tao.toml"
        rules.write_text("")
        count = tmp_path / "cctao-calls"
        slot = tmp_path / "codeteam-slot"
        slot.write_text(
            f"#!{sys.executable}\nimport json, pathlib, sys\n"
            "if sys.argv[1:] == ['cctao', '--version']:\n"
            "    print('cctao 1.2.3')\n"
            "    sys.exit(0)\n"
            "if sys.argv[1:3] != ['cctao', 'check']: sys.exit(2)\n"
            f"with pathlib.Path({str(count)!r}).open('a') as f: f.write('check\\n')\n"
            "print(json.dumps({'exit': 0, 'findings': []}))\n"
        )
        slot.chmod(0o755)
        team.m["land"].pop("check_command")
        team.m["land"]["check_rules"] = str(rules)
        monkeypatch.setattr(ports, "find_tool", lambda name: (str(slot) if name == "codeteam-slot" else None,
                                                             ("PATH", "home")))
        assert tool_check(ports, team, app, wo, []) == 0
        assert count.read_text().splitlines() == ["check"]
        if case == "unrelated-move":
            (web / "web/unrelated").write_text("unrelated\n")
            git(web, "add", "web/unrelated")
        git(web, "commit", "--amend", "-m", "rewritten web work")
    elif case == "held_partner_moved_back":
        git(web, "update-ref", "HEAD", git(web, "rev-parse", "HEAD^"))
    elif case == "held_partner_dropped_input":
        (web / "shared").write_text(git(web, "show", "HEAD^:shared") + "\n")
        git(web, "add", "--sparse", "shared")
        git(web, "commit", "--amend", "-m", "rewritten web work")
    capsys.readouterr()
    result = tool_check(ports, team, app, wo, [])
    output = capsys.readouterr().out
    assert result == expected
    assert ("is not on its landing set's merge" in output) is (expected == 2)
    if expected == 2:
        assert not marker.exists()
        assert not (team.dir / "checks/APP.jsonl").exists()
    else:
        assert "reused the recorded pass" in output
        assert count.read_text().splitlines() == ["check"]
