import json
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("case", ["hand-step-missing", "all-present"])
def test_v55_init_all_steps(runtime_codeteam, v55_zone_team, capfd, case):
    fixture = v55_zone_team
    team = fixture.team
    args = SimpleNamespace(all_lanes=False, lanes="runtime", dry_run=False)
    halted = team.home / "HALTED"
    if case == "hand-step-missing":
        mission = team.home / "MISSION.md"
        mission.unlink()
        with pytest.raises(SystemExit) as error:
            runtime_codeteam.cmd_init(team, args)
        assert str(error.value) == (
            f"init stops at a hand step:\n  step 1, mission: write {mission} from the mission template "
            f"(docs/mission-template.md), or set mission = \"<path>\" in {team.manifest}")
        assert not halted.exists()
        return

    runtime_codeteam.cmd_init(team, args)
    output = capfd.readouterr().out.splitlines()
    assert halted.exists()
    assert [team.manifest.stem, "--install", str(team.root)] in [
        json.loads(line) for line in fixture.generator_log.read_text().splitlines()]
    assert f"project pin {team.repo}" in fixture.codegraph_log.read_text().splitlines()
    assert str(team.repo) in fixture.seed_log.read_text().splitlines()
    for command in ("install-hook", "alpha-install", "service install"):
        assert any(line.startswith("  still to run: ") and command in line for line in output)
    assert any(line.startswith(f"== {team.manifest.stem}") for line in output)
    assert output[-1] == f"done. Next: codeteam2 up {team.manifest}"
