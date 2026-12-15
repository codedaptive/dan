"""A rebase or a new zone tip can carry only the evidence that still applies."""
from functools import partial
from unittest.mock import Mock

import pytest
from dan.fakes.ccjin import Check, FakeReceiptJin
from dan.fakes.team import RequestTeam
from dan.landing.checks.covers import in_cover
from dan.landing.checks.inventory import ccjin_answer
from dan.landing.folders import rebase, validation
from dan.model.history import JoinResult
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
])
def test_only_latest_untouched_zone_pass_stands(case, monkeypatch, zone, passed, changed, expected):
    team, ports = case
    rows = [] if passed is None else [dict(zit=f"zone/{zone}", commit="old", passed=passed)]
    rows.append(dict(zit="zone/other", commit="later", passed=True))
    monkeypatch.setattr(validation, "read_landing_rows", Mock(return_value=rows))
    monkeypatch.setattr(validation, "changed_since", Mock(return_value=changed))
    monkeypatch.setattr(validation, "zone_folder_paths", Mock(return_value=["." if zone == "orc" else zone]))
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


@pytest.mark.parametrize("overlap,changed,rerun", [
    ([], "validation/jin/g4.json", None),
    ([], "other.py", None),
    (["train.py"], "train.py", "training"),
    (["train.py"], "other.py", None),
    (["other.py"], "other.py", "other"),
], ids=["receipts", "disjoint", "shared-file", "still-proven", "other-shared-file"])
def test_rebased_checks_report_each_standing_receipt_and_rerun(case, capsys, overlap, changed, rerun):
    team, ports = case
    ports.here = team.root / "bin"
    ports.files.ensure_folder(team.dir / "tmp")
    ports.find_tool = lambda name: (name, [])
    ports.ccjin_answer = partial(ccjin_answer, ports)
    ports.in_cover = in_cover
    jin = ports.receipts = FakeReceiptJin(ports.clock, {
        "training": Check(("train.py",), bool), "other": Check(("other.py",), bool),
        "unrelated": Check(("elsewhere",), bool),
    })
    jin.files = {"train.py": "request", "other.py": "base"}
    passed = jin.run_checks(team.repo, ("training", "other"))
    before = {row["id"]: row["verdict"] for row in passed["checks"]}
    jin.files[changed] = "zone"
    assert rebase.g1_stands(ports, team, {"tree": str(team.repo)}, JoinResult("moved", {}),
                            overlap, before) is (rerun is None)
    assert capsys.readouterr().out.splitlines() == [
        f"runs again: {key}" if key == rerun else f"receipt stands: {key}" for key in before]
    if not overlap:
        assert not jin.calls


def test_no_overlap_does_not_require_a_repository_wide_pass(case):
    team, ports = case
    rec = {"tree": str(team.repo)}
    assert rebase.g1_stands(ports, team, rec, JoinResult("moved", {}), [], {"unrelated": "unproven"})
    assert not rebase.g1_stands(ports, team, rec, JoinResult("moved", {"work": ["src"]}), [], {})
