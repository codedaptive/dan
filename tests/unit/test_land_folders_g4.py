"""Jin arguments, staging and exit semantics at the G4 boundary."""
from unittest.mock import Mock

import pytest
from dan.fakes.ccjin import Check, FakeReceiptJin
from dan.fakes.team import RequestTeam
from dan.landing.folders import ccjin
from dan.model.process import Result
from dan.testing.landing_folders import folder_case


@pytest.fixture
def case():
    ports = folder_case()
    team = RequestTeam(ports)
    team.m = {"land": {"root_files": ["jin.toml"]}, "lanes": [{"name": "app", "path": "pkg"}]}
    folder = team.root / "zwt/app"
    ports.files.ensure_folder(folder / "pkg")
    ports.files.ensure_folder(team.repo / "pkg")
    ports.files.write_text(team.repo / "pkg/jin.toml", "")
    ports.own_checks_scope = Mock(return_value=None)
    ports.ccjin_run_args = Mock(return_value=["run", "X"])
    ports.find_tool = Mock(return_value=("ccjin", []))
    ports.fresh_failed_receipts = Mock()
    return team, ports, folder


@pytest.mark.parametrize("exit_code", [0, 1, 6])
@pytest.mark.parametrize("fresh", [True, False])
def test_check_selection_and_freshness_precede_run(case, monkeypatch, capsys, exit_code, fresh):
    team, ports, folder = case
    ports.files.write_text(folder / "pkg/jin.toml", "")
    monkeypatch.setattr(ccjin, "team_env", lambda p, t, group: {"group": group})

    def predicate(inputs):
        ports.fresh_failed_receipts.assert_called_once_with(team, folder, [("G4", "ccjin run X")], not_proven=fresh)
        return exit_code == 0

    ports.receipts = FakeReceiptJin(ports.clock, {"X": Check((), predicate)})
    if exit_code == 6:
        ports.receipts.capture_error = Result(6, b"unproven\n")
    assert ccjin.ccjin_zit(ports, team, folder, "app", fresh) == exit_code
    assert ports.receipts.invocations == [(str(folder), ["run","X"], {"group":"integration"}, None)]
    output = capsys.readouterr().out
    assert output.startswith({0:"X proven",1:"X failed",6:"unproven"}[exit_code])
    assert ("could not start" in output) == (exit_code == 6)


def test_missing_lane_manifest_prevents_any_receipt_operation(case, capsys):
    team, ports, folder = case
    assert ccjin.ccjin_zit(ports, team, folder, "app") == 127
    assert f"{folder} lacks pkg/jin.toml" in capsys.readouterr().out
    assert not ports.proc.processes and not ports.fresh_failed_receipts.called


@pytest.mark.parametrize("zone,files,tests", [
    ("app", ["app/tests/integration/test_z.py", "app/tests/integration/test_a.py"],
     ["app/tests/integration/test_a.py", "app/tests/integration/test_z.py"]),
    ("app", ["app/Tests/Integration/x_test.py"], ["app/Tests/Integration/x_test.py"]),
    ("app", ["app/tests/unit/test_a.py"], []),
    ("app", ["app/tests/validation/test_a.py"], []),
    ("app", [], []),
    ("orc", ["other/tests/integration/test_orc.py"], ["other/tests/integration/test_orc.py"]),
    ("orc", ["other/source.py"], []),
])
def test_empty_selection_fails_only_with_integration_files(case, zone, files, tests, capsys):
    team, ports, folder = case
    ports.ccjin_run_args.return_value = ["run"]
    ports.tree_files = Mock(return_value=files)
    ports.zone_integration_tests = Mock(return_value=tests)
    assert ccjin.ccjin_zit(ports, team, folder, zone) == (8 if tests else None)
    ports.zone_integration_tests.assert_called_once_with(team, zone, files)
    expected = (f"zit {zone}: FAIL: holds test file {tests[0]} and selects no zone check; "
                "the zone needs a zone check for its tests" if tests else f"zit {zone}: no zone integration tests")
    assert capsys.readouterr() == (expected + "\n", "")
    assert not ports.proc.processes and not ports.find_tool.called and not ports.fresh_failed_receipts.called


@pytest.mark.parametrize("code,passed", [(None, True), (8, False)])
def test_empty_selection_keeps_exit_in_g4_record(case, monkeypatch, code, passed):
    from dan.landing.folders import zit

    team, ports, folder = case
    monkeypatch.setattr(zit, "ccjin_zit", Mock(return_value=code))
    receipts = Mock(return_value={})
    monkeypatch.setattr(zit, "receipt_files", receipts)
    assert zit._run(ports, team, folder, "app", "tip", None, False) == (
        passed, {"commit": "tip", "ccjin": code, "file_set": {}, "left_out": []})
    receipts.assert_called_once_with(ports, folder)


def test_folder_zone_asks_for_its_own_zone_checks(case):
    team, ports, folder = case
    ports.own_checks_scope.return_value = (".", ["nested"])
    ports.own_check_ids = Mock(return_value=["root", "app"])
    assert ccjin._args(ports, team, folder, "orc") == (["run", "root", "app"], [])
    ports.own_check_ids.assert_called_once_with(folder, ".", ["nested"], "zone")
