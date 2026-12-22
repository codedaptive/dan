# codechi:test zit
"""A rebase or a new zone tip can carry only the evidence that still applies."""
from unittest.mock import Mock

import dan.landing.folders.g4_pass_stands as stands
import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import validation
from dan.testing.landing_folders import folder_case


@pytest.fixture
def case():
    ports = folder_case()
    team = RequestTeam(ports)
    team.m = {"land": {"root_files": ["jin.toml"]}}
    return team, ports


@pytest.mark.parametrize("zone,passed,changed,expected", [
    ("app", True, ["docs/other.txt"], "old"), ("app", True, ["app-other/file.txt"], "old"),
    ("app", True, ["app/a.txt"], None), ("app", False, ["docs/other.txt"], None),
    ("app", None, [], None), ("orc", True, ["docs/other.txt"], None), ("app", True, None, None),
    ("app", "legacy-jin2-after", ["docs/other.txt"], None),
])
def test_only_latest_untouched_zone_pass_stands(case, monkeypatch, zone, passed, changed, expected):
    team, ports = case
    rows = [] if passed is None else [dict(zit=f"zone/{zone}", commit="old", passed=passed is not False)]
    if passed == "legacy-jin2-after":
        rows.append(dict(zit=f"zone/{zone}", commit="new", result_ids=[]))
    rows.append(dict(zit="zone/other", commit="later", passed=True))
    monkeypatch.setattr(stands, "read_landing_rows", Mock(return_value=rows))
    monkeypatch.setattr(stands, "changed_since", Mock(return_value=changed))
    monkeypatch.setattr(stands, "zone_folder_paths", Mock(return_value=["." if zone == "orc" else zone]))
    assert validation.standing_zit_pass(ports, team, zone, "tip") == expected


@pytest.mark.parametrize("carried", [True, False])
def test_carried_pass_skips_rerun_and_duplicate_log(case, monkeypatch, capsys, carried):
    team, ports = case
    team.log = Mock()
    monkeypatch.setattr(validation, "zone_run_tip", Mock(return_value="tip"))
    monkeypatch.setattr(validation, "standing_zit_pass", Mock(return_value="old" if carried else None))
    monkeypatch.setattr(validation, "zit_passes", Mock(return_value=True))
    assert validation.plain_zit_run(ports, team, team.repo, "app", None)
    assert team.log.called == validation.zit_passes.called == (not carried)
    if carried:
        assert "carried from old" in capsys.readouterr().out
    else:
        row = team.log.call_args.args[0]
        assert (row["zit"], row["commit"], row["passed"]) == ("zone/app", "tip", True)
