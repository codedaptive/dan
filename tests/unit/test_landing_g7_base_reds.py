# codechi:test zut
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.checks import g7
from dan.landing.land_files import LANDING_FILE
from dan.landing.landing import failure, verdict
from dan.landing.review.findings import all_findings
from dan.model.errors import JinError
from dan.testing.g7_marker import g7_marker
from landing_cases import base_red_case  # noqa: F401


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
        pytest.param(["tests/app/test_red.py:12 test_base_red"], "queue-unavailable",
                     "tests/app/test_red.py:12 test_base_red", False, 0, id="queue-unavailable"),
        pytest.param(["tests/app/test_red.py:12 test_base_red"], "refused",
                     None, False, 1, id="fresh-proof-refused"),
        pytest.param(["tests/app/test_red.py:12 test_base_red", "linker: symbol table corrupt"], "fail",
                     "linker: symbol table corrupt", True, 1, id="base-red-and-placeless"),
    ],
)
def test_fail_landing_base_reds(base_red_case, monkeypatch, capsys, failures, fresh_outcome, own_red, base_red,
                                prove_count):
    ports, team, rec, folder = base_red_case
    ports.files.ensure_folder("/tmp")
    monkeypatch.setattr(ports.git_history, "add_worktree", Mock(wraps=ports.git_history.add_worktree))
    monkeypatch.setattr(ports.git_history, "checkout", Mock(wraps=ports.git_history.checkout))
    monkeypatch.setattr(ports.jin, "prove", Mock(return_value={
        "exit": 3 if fresh_outcome == "refused" else int(fresh_outcome == "fail"),
        "inventory": 0 if fresh_outcome == "refused" else 1, "answered": 0,
        "ran": 0 if fresh_outcome == "refused" else 1, "remaining": 0,
        "tests": [] if fresh_outcome == "refused" else [
            {"test": "tests/app/test_red.py::test_base_red", "outcome": fresh_outcome,
             "message": "assert 1 == 2", "seconds": 0, "disputed": False, "answered": False,
             "result_id": "fresh-result"}],
        "refusal": "proof selector refused" if fresh_outcome == "refused" else None,
        "findings": [], "feedback": [],
    }))
    tests_for = ports.jin.tests_for
    tested_bases = []

    def observe_base(tree, *args, **kwargs):
        tested_bases.append(ports.git_history.resolve(str(tree), "HEAD"))
        if fresh_outcome == "queue-unavailable":
            raise JinError("ccjin tests-for exited 1: build queue unavailable")
        return tests_for(tree, *args, **kwargs)

    monkeypatch.setattr(ports.jin, "tests_for", observe_base)
    exited = None
    try:
        failure.fail_landing(ports, team, rec, folder, failures)
    except SystemExit as exc:
        exited = exc.code
    except RuntimeError as exc:
        assert str(exc) == "publish reached"
    assert exited == (1 if fresh_outcome == "refused" else None)
    assert ports.jin.prove.call_count == prove_count
    assert tested_bases and set(tested_bases) == {rec["base"]}
    ports.git_history.add_worktree.assert_not_called()
    base_checkouts = [call for call in ports.git_history.checkout.call_args_list if "dan-base-reds-" in call.args[0]]
    assert len(base_checkouts) == len(tested_bases)
    assert all(call.args[1] == rec["base"] and call.kwargs["detached"] is True for call in base_checkouts)
    if prove_count:
        assert ports.jin.prove.call_args.kwargs["level"] == "rit"
        assert ports.jin.prove.call_args.kwargs["base"] == rec["position"]
    if fresh_outcome == "refused":
        notes = [text for to, kind, text in team.notifications if to == "creator" and kind == "NOTE"]
        assert len(notes) == 1 and "proof selector refused" in notes[0]
        assert not any(to == "Coord-app" and kind == "REQUEST" for to, kind, _ in team.notifications)
        assert ports.files.exists(team.dir / "approvals/squash.json")
        assert not [row for row in all_findings(team, ports=ports) if row["by"] == "G7"]
        return
    if fresh_outcome == "queue-unavailable":
        captured = capsys.readouterr()
        assert "build queue unavailable" in captured.out + captured.err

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
    placeless = own_red == "linker: symbol table corrupt"
    assert len(rows) == int(base_red) + int(placeless)
    if base_red:
        assert rows[0]["what"] == "tests/app/test_red.py:12 test_base_red"
    if placeless:
        assert rows[1]["zone"] == "orc" and rows[1]["what"] == "linker: symbol table corrupt"
    assert len([text for _, kind, text in team.notifications
                if kind == "REQUEST" and text.startswith("FIX-FORWARD")]) == int(base_red) + int(placeless)


@pytest.mark.parametrize("fresh_outcome,failures", [
    pytest.param("fail", ["tests/app/test_red.py:12 test_base_red"], id="member-base-red"),
    pytest.param("pass", ["tests/app/test_red.py:12 test_base_red"], id="member-passes-fresh"),
    pytest.param("fail", ["tests/app/test_red.py:12 test_base_red", "linker: symbol table corrupt"],
                 id="base-red-and-placeless"),
])
def test_fail_batch_base_reds(base_red_case, monkeypatch, fresh_outcome, failures):
    ports, team, member, folder = base_red_case
    rec = {"batch": [{key: member[key] for key in ("change_id", "zone", "commit", "position")}],
           "base": member["base"], "position": member["position"],
           "result_ids": member["result_ids"], "changed": []}
    team.save_record(team.dir / LANDING_FILE, rec)
    ports.files.ensure_folder("/tmp")
    monkeypatch.setattr(ports.git_history, "add_worktree", Mock(wraps=ports.git_history.add_worktree))
    monkeypatch.setattr(ports.git_history, "checkout", Mock(wraps=ports.git_history.checkout))
    tests_for = ports.jin.tests_for
    tested_bases = []

    def observe_base(tree, *args, **kwargs):
        tested_bases.append(ports.git_history.resolve(str(tree), "HEAD"))
        return tests_for(tree, *args, **kwargs)

    monkeypatch.setattr(ports.jin, "tests_for", observe_base)
    ports.history.resolve_revision = Mock(return_value=("A", "squash"))
    ports.history.squash_out = Mock(side_effect=lambda *args: "A" if args[-1] == "zone/app" else None)
    monkeypatch.setattr(ports.jin, "prove", Mock(return_value={
        "exit": int(fresh_outcome == "fail"), "inventory": 1, "answered": 0, "ran": 1, "remaining": 0,
        "tests": [{"test": "tests/app/test_red.py::test_base_red", "outcome": fresh_outcome,
                   "message": "assert 1 == 2", "seconds": 0, "disputed": False, "answered": False,
                   "result_id": "fresh-result"}], "refusal": None, "findings": [], "feedback": [],
    }))
    try:
        failure.fail_batch(ports, team, rec, folder, failures)
    except RuntimeError as exc:
        assert str(exc) == "publish reached"

    assert ports.jin.prove.call_count == 1
    assert tested_bases and set(tested_bases) == {rec["base"]}
    ports.git_history.add_worktree.assert_not_called()
    base_checkouts = [call for call in ports.git_history.checkout.call_args_list if "dan-base-reds-" in call.args[0]]
    assert len(base_checkouts) == len(tested_bases)
    assert all(call.args[1] == rec["base"] and call.kwargs["detached"] is True for call in base_checkouts)
    assert ports.jin.prove.call_args.kwargs["level"] == "rit"
    assert ports.jin.prove.call_args.kwargs["base"] == rec["position"]
    requests = [text for to, kind, text in team.notifications
                if to == "Coord-app" and kind == "REQUEST" and not text.startswith("FIX-FORWARD")]
    rows = [row for row in all_findings(team, ports=ports) if row["by"] == "G7"]
    if len(failures) == 2:
        assert requests == []
        assert ports.files.exists(team.dir / "approvals/squash.json")
        assert [(row["zone"], row["what"]) for row in rows] == [
            ("app", "tests/app/test_red.py:12 test_base_red"), ("orc", "linker: symbol table corrupt")]
        assert any(to == "orc" and kind == "REQUEST" and "linker: symbol table corrupt" in text
                   for to, kind, text in team.notifications)
        assert "A" in json.loads(ports.files.read_text(team.dir / "v55-holds.json"))
        ports.history.publish.assert_not_called()
    elif fresh_outcome == "fail":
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
