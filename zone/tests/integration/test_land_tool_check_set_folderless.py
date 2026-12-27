# codechi:test zit
import re

import pytest

from dan.landing.checks.set_check import tool_check_set
from dan.landing.checks.set_pins import set_pins
from test_land_tool_check_set import set_setup
from test_land_tool_check_set_chain import chain_case


@pytest.mark.parametrize("scenario", ["refusal", "unreadable-pin", "pin-moves"])
def test_folderless_member(chain_case, capsys, scenario):
    case = chain_case("two")
    tree = case.repo.parent / ("not-a-checkout" if scenario == "unreadable-pin" else "missing")
    if scenario == "unreadable-pin":
        tree.mkdir()
    case.team.save_wo({**case.team.wo("A"), "tree": str(tree)})
    members = [{"zone": "a", "wo": "A"}]
    if scenario in ("refusal", "unreadable-pin"):
        capsys.readouterr()
        assert tool_check_set(case.ports, case.team, "NAME") != 0
        output = capsys.readouterr()
        lines = [line for line in output.out.splitlines()
                 if line.startswith("tool-check --set NAME: REFUSED: the check could not run:")]
        assert len(lines) == 1
        assert "Traceback" not in output.out + output.err
        assert all(not path.exists() for path in case.records.values())
        if scenario == "refusal":
            assert "a:A" in lines[0] and "no request folder" in lines[0]
            assert f"codeteam-land {case.team.manifest} wo-cut a A" in lines[0]
            assert re.search(r"\bjoin\b", lines[0]) is None
        else:
            assert "a:A pin cannot be read" in lines[0]
        return

    tip = case.git(case.repo, "rev-parse", "refs/heads/zone/a")
    assert set_pins(case.ports, case.team, members) == [f"a:A@{tip}"]
    zone = case.repo.parent / "zone-a"
    case.git(case.repo, "worktree", "add", str(zone), "zone/a")
    case.git(zone, "commit", "--allow-empty", "-m", "move zone tip")
    moved_tip = case.git(case.repo, "rev-parse", "refs/heads/zone/a")
    assert moved_tip != tip
    assert set_pins(case.ports, case.team, members) == [f"a:A@{moved_tip}"]
    folder = case.repo.parent / "cut-A"
    case.git(case.repo, "worktree", "add", "-b", "req/a/rwt-A", str(folder), "zone/a")
    case.git(folder, "commit", "--allow-empty", "-m", "request work")
    folder_head = case.git(folder, "rev-parse", "HEAD")
    case.team.save_wo({**case.team.wo("A"), "tree": str(folder)})
    assert folder_head != moved_tip
    assert set_pins(case.ports, case.team, members) == [f"a:A@{folder_head}"]
    case.git(case.repo, "update-ref", "refs/heads/zone/a", folder_head)
    case.team.save_wo({**case.team.wo("A"), "tree": str(tree), "joined": "now", "joined_tip": folder_head})
    assert set_pins(case.ports, case.team, members) == [f"a:A@{folder_head}"]
