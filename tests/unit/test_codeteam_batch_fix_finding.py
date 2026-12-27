# codechi:test zut
import contextlib
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.integration.batch_fix_finding import batch_fix_finding


def _setup(tmp_path, existing=()):
    items = list(existing)
    records = {"a": {"wo": "a", "feature": "old", "zone": "A"},
               "b": {"wo": "b", "feature": "new", "zone": "B"}}
    team = SimpleNamespace(integration="integration", manifest=tmp_path / "team.toml", v55=False,
                           wo=lambda wo: records[wo], notify=Mock(), log=Mock())
    land = SimpleNamespace(FindingsLock=lambda team_: contextlib.nullcontext(),
                           entry_members=lambda entry: entry["tips"], all_findings=lambda team_: items,
                           landed_rec=lambda team_, wo: records[wo], feature_of=lambda rec: rec["feature"],
                           load_findings=lambda team_, feature: items,
                           save_findings=Mock(), now=lambda: "time", is_test_step=lambda name: name.startswith("tests "),
                           step_owner=lambda team_, name: name.removeprefix("tests "),
                           fix_forward_owner=lambda team_, folder: {"share/x": "beta"}.get(folder, "orc"),
                           zone_session=lambda team_, zone: "Orchestrator" if zone == "orc" else "Coord-" + zone)
    kept = [(tmp_path / "a.json", {"tips": [["a", "ta"]]}),
            (tmp_path / "b.json", {"tips": [["b", "tb"]]})]
    run = {"commit": "1234567890abcdef", "results": [
        {"name": "tests owner", "outcome": "FAIL", "failing": ["test_bad"], "log": "/logs/fail"},
        {"name": "tests pass", "outcome": "PASS"}]}
    return team, land, kept, run, items


def test_unmatched_failure_opens_and_routes_finding_on_newest_feature(tmp_path):
    team, land, kept, run, items = _setup(tmp_path)
    batch_fix_finding(team, land, kept, run)
    assert len(items) == 1
    finding = items[0]
    assert {key: finding[key] for key in ("id", "by", "wos", "zone", "severity", "kind", "test", "Ms",
                                          "batch_commit")} == {
        "id": "new#1", "by": "queue-run", "wos": ["a", "b"], "zone": "owner", "severity": 2,
        "kind": "test", "test": "tests owner", "Ms": [], "batch_commit": "1234567890abcdef"}
    assert all(text in finding["what"] for text in ("tests owner", "1234567890", "integration", "test_bad",
                                                    "/logs/fail"))
    assert "fails in the combined integration tests' batch run at" in finding["what"]
    assert "Stage 2" not in finding["what"]
    assert "incomplete" not in finding["what"]
    land.save_findings.assert_called_once_with(team, "new", items)
    recipient, kind, text = team.notify.call_args.args
    assert (recipient, kind) == ("Coord-owner", "REQUEST")
    assert "FIX-FORWARD new#1 | zone owner | test tests owner |" in text
    team.log.assert_not_called()


@pytest.mark.parametrize("v55, command", [
    pytest.param(True, "squash owner --fixes new#1", id="v55"),
    pytest.param(False, "land <wo> --fixes new#1", id="v54"),
])
def test_new_finding_request_routes_by_version(tmp_path, v55, command):
    team, land, kept, run, _ = _setup(tmp_path)
    team.v55 = v55
    batch_fix_finding(team, land, kept, run)
    recipient, kind, text = team.notify.call_args.args
    assert (recipient, kind) == ("Coord-owner", "REQUEST")
    assert f"codeteam-land {team.manifest} {command}" in text
    if v55:
        assert "land <wo>" not in text


def test_existing_open_finding_gets_batch_commit_not_ms_without_new_finding_or_request(tmp_path):
    team, land, kept, run, items = _setup(tmp_path, [{"id": "old#1", "state": "open", "test": "tests owner",
                                                     "Ms": ["older"]}])
    batch_fix_finding(team, land, kept, run)
    assert len(items) == 1
    assert items[0]["Ms"] == ["older"]
    assert items[0]["batch_commit"] == "1234567890abcdef"
    team.notify.assert_not_called()
    land.save_findings.assert_called_once_with(team, "old", items)


def test_incomplete_callees_are_in_finding_and_request(tmp_path):
    team, land, kept, run, items = _setup(tmp_path)
    run["results"][0]["callees_incomplete"] = ["test_a", "test_b"]
    batch_fix_finding(team, land, kept, run)
    for text in (items[0]["what"], team.notify.call_args.args[2]):
        for token in ("CodeGraph", "incomplete", "test_a", "test_b"):
            assert token in text
        assert "not incomplete" not in text


@pytest.mark.parametrize("results, expected", [
    pytest.param([{"name": "tests refused", "outcome": "REFUSED", "refused": "tool unavailable"}],
                 {}, id="refused-alone"),
    pytest.param([{"name": "tests refused", "outcome": "REFUSED", "refused": "tool unavailable"},
                  {"name": "tests beta", "outcome": "FAIL"}],
                 {"tests beta": ("beta", None, False)}, id="refused-beside-fail"),
    pytest.param(
        [{"name": "tests alpha", "outcome": "FAIL", "tail": [
             "tool-check: REFUSED: the check could not run: earlier cause",
             "tool-check: REFUSED: the check could not run: cctao is not on PATH nor in /home/fixture/.local/bin", "end"]},
         {"name": "tests beta", "outcome": "FAIL", "tail": [
             "tool-check: REFUSED: the check could not run: cctao is not on PATH nor in /home/fixture/.local/bin", "end"]},
         {"name": "tests gamma", "outcome": "FAIL", "tail": [
             "start", "tool-check: REFUSED: the check could not run: cctao is not on PATH nor in /home/fixture/.local/bin"]}],
        {"compile batch (the check could not run: cctao is not on PATH nor in /home/fixture/.local/bin)": ("orc", "cctao is not on PATH nor in /home/fixture/.local/bin", True)},
        id="all_same_cause"),
    pytest.param(
        [{"name": "tests alpha", "outcome": "FAIL", "tail": [
             "tool-check: REFUSED: the check could not run: cctao is not on PATH nor in /home/fixture/.local/bin"]},
         {"name": "tests beta", "outcome": "FAIL", "tail": [
             "tool-check: REFUSED: the check could not run: git rev-parse failed"]}],
        {"tests alpha": ("alpha", "cctao is not on PATH nor in /home/fixture/.local/bin", False),
         "tests beta": ("beta", "git rev-parse failed", False)},
        id="two_causes"),
    pytest.param(
        [{"name": "tests alpha", "outcome": "FAIL", "tail": [
             "tool-check: REFUSED: the check could not run: cctao is not on PATH nor in /home/fixture/.local/bin"]},
         {"name": "tests beta", "outcome": "FAIL", "tail": ["FAILED test_beta"]}],
        {"tests alpha": ("alpha", "cctao is not on PATH nor in /home/fixture/.local/bin", False), "tests beta": ("beta", None, False)},
        id="real_among_refused"),
    pytest.param(
        [{"name": "tests alpha", "outcome": "FAIL", "tail": ["FAILED test_alpha"]},
         {"name": "tests beta", "outcome": "FAIL"}],
        {"tests alpha": ("alpha", None, False), "tests beta": ("beta", None, False)},
        id="no_could_not_run"),
    pytest.param(
        [{"name": "compile alpha (share/x)", "outcome": "FAIL"}],
        {"compile alpha (share/x)": ("beta", None, False)},
        id="compile_folder_owner"),
    pytest.param(
        [{"name": "tests alpha", "outcome": "SKIPPED", "tail": [
             "tool-check: SKIPPED: the check could not run: no check declared for share/x"]}],
        {}, id="skipped_is_no_finding"),
])
def test_could_not_run_steps(tmp_path, results, expected):
    team, land, kept, run, items = _setup(tmp_path)
    run["results"] = results
    batch_fix_finding(team, land, kept, run)

    assert len(items) == len(expected)
    assert {finding["test"] for finding in items} == set(expected)
    if expected:
        assert land.save_findings.call_args.args == (team, "new", items)
    assert team.notify.call_count == len(expected)
    for finding in items:
        zone, cause, batch = expected[finding["test"]]
        assert finding["zone"] == zone
        if batch:
            assert finding["where"] == finding["test"]
        requests = [call.args for call in team.notify.call_args_list
                    if call.args[2].startswith(f"FIX-FORWARD {finding['id']} ")]
        assert len(requests) == 1
        recipient, kind, text = requests[0]
        assert (recipient, kind) == ("Orchestrator" if zone == "orc" else "Coord-" + zone, "REQUEST")
        if cause:
            assert f"did not complete (the check could not run: {cause})" in text
            assert "no verdict on the code" in text
            assert f"finding-drop {finding['id']}" in text
            assert "--fixes" not in text
            assert "Route as a work order" not in text
        else:
            assert "Route as a work order" in text
            assert f"--fixes {finding['id']}" in text


def test_exception_is_logged_and_does_not_escape(tmp_path):
    team, land, kept, run, _ = _setup(tmp_path)
    land.all_findings = Mock(side_effect=ValueError("broken"))
    assert batch_fix_finding(team, land, kept, run) is None
    event = team.log.call_args.args[0]
    assert event["wos"] == ["a", "b"]
    assert event["time"] == "time"
    assert "broken" in event["batch_finding_error"]
