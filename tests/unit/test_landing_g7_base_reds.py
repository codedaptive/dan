# codechi:test zut
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.ccjin import FakeJin
from dan.landing.checks import comparison, g7
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE, POSITIONS_FILE
from dan.landing.landing import failure, verdict
from dan.landing.publication import gate
from dan.landing.review.findings import all_findings
from dan.model.process import Result
from dan.testing.g7_marker import g7_marker


def _rev_parse(call):
    assert call.argv[1:4] == ("rev-parse", "-q", "--verify"), call.argv
    return 0, Result(0, call.argv[4].removesuffix("^{commit}").encode() + b"\n")


@pytest.fixture
def base_red_case(landing_case, monkeypatch):
    ports, team = landing_case
    team.m = {"base": "main", "land": {"jin": 2, "seed_index": False}, "env": {"TMPDIR": "/tmp"}}
    team.zones = {"app": ["tests/app"]}
    team.lab = False
    ports.output = print
    ports.error = print
    ports.here = Path("/bin")
    ports.files.ensure_folder(team.repo / ".git")
    team.save_record(team.dir / "ccwuji-setup.json", {})
    ports.proc.programs["git"] = _rev_parse
    ports.jin = FakeJin(ports.clock, {})
    ports.jin.files = {"tests/app/test_red.py": "base-content"}
    ports.jin.results = {
        ("tests/app/test_red.py::test_base_red", (("tests/app/test_red.py", "base-content"),)):
            ("base-result", "fail", 0),
    }
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.working(repo).files["tests/app/test_red.py"] = b"base-content"
    git.stage(repo)
    base = git.commit(repo, "base")
    folder = team.root / INTEGRATION_FOLDER
    ports.files.ensure_folder(folder)
    git.add_worktree(repo, str(folder), base, branch=team.integration)
    git.working(str(folder)).files["tests/app/test_red.py"] = b"landing-content"
    git.stage(str(folder))
    tip = git.commit(str(folder), "landing")
    ports.history.wuji.trees[tip] = {}
    monkeypatch.setattr(gate, "integration_tip", lambda *_: tip)
    ports.history.reset_integration = Mock(return_value=base)
    ports.history.publish = Mock(side_effect=RuntimeError("publish reached"))
    rec = {"change_id": "A", "zone": "app", "commit": "squash", "base": base,
           "position": tip, "result_ids": ["landing-result"], "changed": []}
    team.save_record(team.dir / LANDING_FILE, rec)
    team.save_record(team.dir / POSITIONS_FILE, {"refs": {"refs/heads/main": base,
                                                           "refs/heads/integration": tip}})
    ports.files.ensure_folder(team.dir / "approvals")
    team.save_record(team.dir / "approvals/squash.json", {"commit_id": "squash", "zone": "app"})
    return ports, team, rec, folder


@pytest.mark.parametrize(
    "tests,findings,expected,failures,location,placeless,refused",
    [
        ([], ["crates/x/tests/clippy_exclude_all_tests.rs:89: clippy::needless_return"],
         ["crates/x/tests/clippy_exclude_all_tests.rs:89: clippy::needless_return"],
         ["crates/x/tests/clippy_exclude_all_tests.rs:89 clippy::needless_return"],
         "crates/x/tests/clippy_exclude_all_tests.rs:89", None, False),
        ([{"test": "tests/app/test_own.py::test_own_red", "outcome": "fail", "message": "assert 1 == 2",
           "disputed": False, "answered": True, "result_id": None}], [],
         ["tests/app/test_own.py::test_own_red: assert 1 == 2"],
         ["tests/app/test_own.py:3 test_own_red"], "tests/app/test_own.py:3", None, False),
        ([], [], None, ["tests/app/test_own.py:3 test_own_red"], None, None, True),
        ([{"test": "tests/app/test_own.py::test_own_red", "outcome": "fail", "message": "assert 1 == 2",
           "disputed": False, "answered": True, "result_id": None}], ["linker: symbol table corrupt"],
         ["tests/app/test_own.py::test_own_red: assert 1 == 2", "linker: symbol table corrupt"],
         ["tests/app/test_own.py:3 test_own_red", "linker: symbol table corrupt"],
         "tests/app/test_own.py:3", "linker: symbol table corrupt", False),
        ([{"test": "tests/app/test_own.py::test_own_red", "outcome": "fail", "message": "assert 1 == 2",
           "disputed": False, "answered": True, "result_id": None}], [],
         ["tests/app/test_own.py::test_own_red: assert 1 == 2"],
         ["tests/app/test_other.py:7 test_other_red"], None, None, True),
    ],
    ids=["finding-sends-back", "failed-row-sends-back", "names-no-failure-refused",
         "placeless-beside-send-back", "unrecorded-failure-refused"],
)
def test_g7_fail_verdict_after_stop(base_red_case, monkeypatch, capsys, tests, findings, expected, failures, location,
                                    placeless, refused):
    ports, team, rec, folder = base_red_case
    path = team.dir / LANDING_FILE
    marker = g7_marker(ports, "live")
    ports.pid = marker["g7_pid"]
    monkeypatch.setattr(ports.jin, "prove", Mock(return_value={
        "exit": 1, "inventory": 0, "answered": 0, "ran": 0, "remaining": 0,
        "tests": tests, "refusal": None, "findings": findings, "feedback": [],
    }))
    with pytest.raises(SystemExit) as result:
        g7.cmd_g7_run(ports, team, None)
    assert result.value.code == 3
    before = ports.files.read_text(path)
    saved = json.loads(before)
    assert "g7_tested" not in saved
    if expected is None:
        assert "g7_jin_failed" not in saved
    else:
        assert saved["g7_jin_failed"] == expected

    args = SimpleNamespace(change=None, verdict="fail", failure=failures)
    if not refused:
        verdict.cmd_land_verdict(ports, team, args)
        ports.history.reset_integration.assert_called_once_with(folder, team.integration, rec["base"])
        assert not ports.files.exists(team.dir / "approvals/squash.json")
        requests = [text for to, kind, text in team.notifications if to == "Coord-app" and kind == "REQUEST"]
        assert len(requests) == 1 and location in requests[0]
        if placeless:
            assert placeless not in requests[0]
            rows = [row for row in all_findings(team, ports=ports) if row["by"] == "G7"]
            assert len(rows) == 1
            assert rows[0]["zone"] == "orc" and rows[0]["what"] == placeless
            requests = [text for to, kind, text in team.notifications
                        if to == team.c("orchestrator", "orc") and kind == "REQUEST"
                        and text.startswith("FIX-FORWARD ")]
            assert len(requests) == 1
    else:
        code = None
        try:
            verdict.cmd_land_verdict(ports, team, args)
        except SystemExit as result:
            code = result.code
        assert code == 2
        captured = capsys.readouterr()
        assert "land-verdict fail" in captured.out + captured.err
        assert ports.files.read_text(path) == before
        assert ports.files.exists(team.dir / "approvals/squash.json")
        ports.history.reset_integration.assert_not_called()
        assert not any(kind == "REQUEST" for _, kind, _ in team.notifications)


@pytest.mark.parametrize(
    "failures,fresh_outcome,own_red,base_red,prove_count",
    [
        pytest.param(["tests/app/test_red.py:12 test_base_red"], "fail", None, True, 1, id="all-base"),
        pytest.param(["tests/app/test_red.py:12 test_base_red"], "pass",
                     "tests/app/test_red.py:12 test_base_red", False, 1, id="all-base-passes-fresh"),
        pytest.param(["tests/app/test_red.py:12 test_base_red", "tests/app/test_own.py:3 test_own_red"], "fail",
                     "tests/app/test_own.py:3 test_own_red", True, 1, id="mixed-base-and-own"),
        pytest.param(["tests/app/test_red.py:12 test_base_red", "tests/app/test_red.py:14 test_base_red_extra"],
                     "fail", "tests/app/test_red.py:14 test_base_red_extra", True, 1,
                     id="own-name-extends-base-red"),
        pytest.param(["tests/app/test_own.py:3 test_own_red"], "pass", "tests/app/test_own.py:3 test_own_red",
                     False, 0, id="no-base-receipt"),
    ],
)
def test_fail_landing_base_reds(base_red_case, monkeypatch, failures, fresh_outcome, own_red, base_red, prove_count):
    ports, team, rec, folder = base_red_case
    monkeypatch.setattr(ports.jin, "prove", Mock(return_value={
        "exit": int(fresh_outcome == "fail"), "inventory": 1, "answered": 0, "ran": 1, "remaining": 0,
        "tests": [{"test": "tests/app/test_red.py::test_base_red", "outcome": fresh_outcome,
                   "message": "assert 1 == 2", "seconds": 0, "disputed": False, "answered": False,
                   "result_id": "fresh-result"}], "refusal": None, "findings": [], "feedback": [],
    }))
    try:
        failure.fail_landing(ports, team, rec, folder, failures)
    except RuntimeError as exc:
        assert str(exc) == "publish reached"

    requests = [text for to, kind, text in team.notifications
                if to == "Coord-app" and kind == "REQUEST" and not text.startswith("FIX-FORWARD")]
    if own_red:
        assert len(requests) == 1
        assert own_red in requests[0]
        if base_red:
            assert "tests/app/test_red.py:12 test_base_red;" not in requests[0]
        assert not ports.files.exists(team.dir / "approvals/squash.json")
        ports.history.publish.assert_not_called()
    else:
        assert requests == []
        assert ports.files.exists(team.dir / "approvals/squash.json")
        ports.history.publish.assert_called_once()
        ports.history.reset_integration.assert_not_called()
        assert "g7-no-new-failure" in ports.history.wuji.evidence[rec["position"]]
    rows = [row for row in all_findings(team, ports=ports) if row["by"] == "G7"]
    assert len(rows) == int(base_red)
    if base_red:
        assert rows[0]["what"] == "tests/app/test_red.py:12 test_base_red"
    assert len([text for _, kind, text in team.notifications
                if kind == "REQUEST" and text.startswith("FIX-FORWARD")]) == int(base_red)
    assert ports.jin.prove.call_count == prove_count
    if prove_count:
        assert ports.jin.prove.call_args.kwargs["level"] == "rit"
        assert ports.jin.prove.call_args.kwargs["base"] == rec["position"]


@pytest.mark.parametrize("outcome", ["fails-on-base", "one-out-sends-back", "none-clears"])
def test_g7_fail_verdict_unowned_batch(base_red_case, monkeypatch, outcome):
    ports, team, member, folder = base_red_case
    team.zones["web"] = ["tests/web"]
    team.save_record(team.dir / "approvals/web-squash.json", {"commit_id": "web-squash", "zone": "web"})
    rec = {"batch": [{key: member[key] for key in ("change_id", "zone", "commit", "position")},
                     {"change_id": "B", "zone": "web", "commit": "web-squash", "position": member["position"]}],
           "base": member["base"], "position": member["position"],
           "result_ids": member["result_ids"], "changed": [], "g7_jin_failed": ["test_something_red"]}
    team.save_record(team.dir / LANDING_FILE, rec)
    monkeypatch.setattr(ports.jin, "tests_for", Mock(return_value=[]))
    landings = []
    held = []
    wait = Mock()

    def land_batch(ports, team, ids, *, zones):
        landings.append(ids)
        return folder, {**rec, "batch": [m for m in rec["batch"] if m["change_id"] in ids]}

    monkeypatch.setattr(comparison.landing_assemble, "land_batch", land_batch)
    monkeypatch.setattr(comparison.publication_reset, "reset_landing", Mock(return_value=rec["base"]))
    monkeypatch.setattr(comparison.landing_holds, "hold_squash", lambda p, t, change, why: held.append(change))
    monkeypatch.setattr(comparison.landing_waiting, "wait_for_verdict", wait)
    outcomes = iter(["fail"] if outcome == "fails-on-base" else
                    ["pass", "fail", "pass" if outcome == "one-out-sends-back" else "fail"])

    def prove(root, *, level, base=None, within=None, env=None):
        result = next(outcomes)
        return {"exit": int(result == "fail"), "inventory": 1, "answered": 0, "ran": 1, "remaining": 0,
                "tests": [{"test": "test_something_red", "outcome": result, "message": "",
                           "disputed": False, "answered": False, "result_id": "result"}],
                "refusal": None, "findings": [], "feedback": []}

    monkeypatch.setattr(ports.jin, "prove", Mock(side_effect=prove))
    try:
        verdict.cmd_land_verdict(ports, team, SimpleNamespace(
            change=None, verdict="fail", failure=["test_something_red"]))
    except RuntimeError as exc:
        assert outcome == "fails-on-base" and str(exc) == "publish reached"

    assert landings == ([["A", "B"]] if outcome == "fails-on-base" else [["B"], ["A"]])
    assert ports.jin.prove.call_count == (1 if outcome == "fails-on-base" else 3)
    assert wait.call_count == int(outcome == "one-out-sends-back")
    assert ports.jin.prove.called
    assert ports.jin.prove.call_args_list[0].kwargs["level"] == "rit"
    requests = [(to, text) for to, kind, text in team.notifications if kind == "REQUEST"]
    member_requests = [(to, text) for to, text in requests
                       if to in ("Coord-app", "Coord-web") and not text.startswith("FIX-FORWARD ")]
    assert ports.files.exists(team.dir / "approvals/squash.json")
    if outcome == "fails-on-base":
        assert member_requests == []
        assert ports.files.exists(team.dir / "approvals/web-squash.json")
        ports.history.publish.assert_called_once()
        assert "g7-no-new-failure" in ports.history.wuji.evidence[rec["position"]]
        rows = [row for row in all_findings(team, ports=ports) if row["by"] == "G7"]
        assert len(rows) == 1 and rows[0]["zone"] == "orc" and rows[0]["what"] == "test_something_red"
    elif outcome == "one-out-sends-back":
        assert len(member_requests) == 1 and member_requests[0][0] == "Coord-web"
        assert not ports.files.exists(team.dir / "approvals/web-squash.json")
        ports.history.publish.assert_not_called()
    else:
        assert member_requests == []
        ports.history.publish.assert_not_called()
        orc = [text for to, text in requests if to == team.c("orchestrator", "orc")
               and "G7 batch A, B" in text]
        assert len(orc) == 1
        assert held == ["A", "B"]


@pytest.mark.parametrize("fresh_outcome", [
    pytest.param("fail", id="member-base-red"),
    pytest.param("pass", id="member-passes-fresh"),
])
def test_fail_batch_base_reds(base_red_case, monkeypatch, fresh_outcome):
    ports, team, member, folder = base_red_case
    rec = {"batch": [{key: member[key] for key in ("change_id", "zone", "commit", "position")}],
           "base": member["base"], "position": member["position"],
           "result_ids": member["result_ids"], "changed": []}
    team.save_record(team.dir / LANDING_FILE, rec)
    monkeypatch.setattr(ports.jin, "prove", Mock(return_value={
        "exit": int(fresh_outcome == "fail"), "inventory": 1, "answered": 0, "ran": 1, "remaining": 0,
        "tests": [{"test": "tests/app/test_red.py::test_base_red", "outcome": fresh_outcome,
                   "message": "assert 1 == 2", "seconds": 0, "disputed": False, "answered": False,
                   "result_id": "fresh-result"}], "refusal": None, "findings": [], "feedback": [],
    }))
    try:
        failure.fail_batch(ports, team, rec, folder, ["tests/app/test_red.py:12 test_base_red"])
    except RuntimeError as exc:
        assert str(exc) == "publish reached"

    requests = [text for to, kind, text in team.notifications
                if to == "Coord-app" and kind == "REQUEST" and not text.startswith("FIX-FORWARD")]
    rows = [row for row in all_findings(team, ports=ports) if row["by"] == "G7"]
    if fresh_outcome == "fail":
        assert requests == []
        assert ports.files.exists(team.dir / "approvals/squash.json")
        assert not any("held for attribution" in text for _, _, text in team.notifications)
        assert len(rows) == 1 and rows[0]["what"] == "tests/app/test_red.py:12 test_base_red"
        assert len([text for _, kind, text in team.notifications
                    if kind == "REQUEST" and text.startswith("FIX-FORWARD")]) == 1
        ports.history.publish.assert_called_once()
        ports.history.reset_integration.assert_not_called()
    else:
        assert len(requests) == 1 and "tests/app/test_red.py:12 test_base_red" in requests[0]
        assert not ports.files.exists(team.dir / "approvals/squash.json")
        assert rows == []
        ports.history.publish.assert_not_called()
    assert ports.jin.prove.call_count == 1
    assert ports.jin.prove.call_args.kwargs["level"] == "rit"
    assert ports.jin.prove.call_args.kwargs["base"] == rec["position"]
