import pytest

from dan.landing.checks.set_check import tool_check_set
from dan.landing.checks.set_pins import set_pins
from test_land_tool_check_set import set_setup
from test_land_tool_check_set_chain import chain_case


@pytest.mark.parametrize("scenario", ["refusal", "pin-moves"])
def test_folderless_member(chain_case, capsys, scenario):
    case = chain_case("two")
    case.team.save_wo({**case.team.wo("A"), "tree": str(case.repo.parent / "missing")})
    members = [{"zone": "a", "wo": "A"}]
    if scenario == "refusal":
        capsys.readouterr()
        assert tool_check_set(case.ports, case.team, "NAME") != 0
        output = capsys.readouterr()
        assert any(line.startswith("tool-check --set NAME: REFUSED: the check could not run:")
                   and "a:A" in line and "no request folder" in line for line in output.out.splitlines())
        assert "Traceback" not in output.out + output.err
        assert all(not path.exists() for path in case.records.values())
        return

    tip = case.git(case.repo, "rev-parse", "refs/heads/zone/a")
    assert set_pins(case.ports, case.team, members) == [f"a:A@{tip}"]
    zone = case.repo.parent / "zone-a"
    case.git(case.repo, "worktree", "add", str(zone), "zone/a")
    case.git(zone, "commit", "--allow-empty", "-m", "move zone tip")
    moved_tip = case.git(case.repo, "rev-parse", "refs/heads/zone/a")
    assert moved_tip != tip
    assert set_pins(case.ports, case.team, members) == [f"a:A@{moved_tip}"]
