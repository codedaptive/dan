# codechi:test zit
"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""

import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

import dan.landing.validation.reruns as subject
import pytest
from dan.landing.validation import log as validation_log
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.mark.parametrize("v55", [False, True])
def test_history_failure_becomes_load_and_run_passes(ports, tmp_path, v55):
    team = SimpleNamespace(dir=tmp_path, repo=tmp_path, v55=v55, notify=Mock())
    row = {"result": "fail", "seconds": 20, "tests": [{"name": "a", "result": "fail", "seconds": 7}]}
    history = [{"commit": "P", "result": "pass", "tests": [{"name": "a", "result": "pass"}]}]
    with (
        patch.object(ports, "validation_rows", return_value=history),
        patch.object(subject, "changed_since", return_value=["docs/a.md"], create=True),
        patch.object(subject, "touches_test", return_value=False, create=True),
        patch.object(subject, "rerun_alone", create=True) as rerun,
        patch.object(ports, "validation_zone", return_value="app"),
        patch.object(subject, "load_average", return_value=1.2, create=True),
        patch.object(ports, "now", return_value="now"),
    ):
        assert subject.sort_failures(ports, team, {"local": True, "path": tmp_path}, "C", row) == ["a"]
    rerun.assert_not_called()
    team.notify.assert_not_called()
    assert row["result"] == "pass"
    assert row["counted_as_passed"] is True
    assert row["tests"][0]["result"] == "load"
    assert row["tests"][0]["load_rule"] == 1
    lines = [json.loads(line) for line in ports.files.read_text((tmp_path / "load-failures.jsonl")).splitlines()]
    failure = next(line for line in lines if line["kind"] == "load failure")
    assert {
        k: failure[k]
        for k in (
            "time",
            "rule",
            "commit",
            "test",
            "zone",
            "run_seconds",
            "test_seconds",
            "load_average",
            "passed_at",
            "load_failures",
        )
    } == {
        "time": "now",
        "rule": 1,
        "commit": "C",
        "test": "a",
        "zone": "app",
        "run_seconds": 20,
        "test_seconds": 7,
        "load_average": 1.2,
        "passed_at": "P",
        "load_failures": 1,
    }
    assert "SPEC v5.5 Stage 7 step" in failure["reason"] and "creator #7311" in failure["reason"]
    assert failure["reason"].startswith("rule 1:") and "SPEC v5.5 Stage 7 step 5" in failure["reason"]
    assert any(line["kind"] == "run counted as passed" and line["tests"] == ["a"] for line in lines)


@pytest.mark.parametrize("v55", [False, True])
@pytest.mark.parametrize(
    "rerun,result,rule,kind",
    [("pass", "load", 2, "load failure"), ("fail", "fail", None, "real failure"), (None, "fail", None, "real failure")],
)
# History present but git cannot say what changed since (changed_since None): rule 1 cannot apply, so it goes to the
# rerun exactly as with no history.
@pytest.mark.parametrize(
    "history", [[], [{"commit": "P", "result": "pass", "tests": [{"name": "a", "result": "pass"}]}]]
)
def test_no_history_rerun_result_and_log(ports, tmp_path, v55, rerun, result, rule, kind, history):
    team = SimpleNamespace(dir=tmp_path, repo=tmp_path, v55=v55, notify=Mock())
    row = {"result": "fail", "seconds": 20, "tests": [{"name": "a", "result": "fail", "seconds": 7}]}
    with (
        patch.object(ports, "validation_rows", return_value=history),
        patch.object(subject, "changed_since", return_value=None, create=True),
        patch.object(subject, "rerun_alone", return_value=rerun, create=True) as retry,
        patch.object(ports, "validation_zone", return_value="app"),
        patch.object(subject, "load_average", return_value=1.2, create=True),
        patch.object(ports, "now", return_value="now"),
    ):
        subject.sort_failures(ports, team, {"path": tmp_path, "local": True}, "C", row)
    retry.assert_called_once()
    assert row["tests"][0]["result"] == result
    if rule:
        assert row["tests"][0]["load_rule"] == rule
    lines = [json.loads(line) for line in ports.files.read_text((tmp_path / "load-failures.jsonl")).splitlines()]
    line = next(line for line in lines if line["kind"] == kind)
    assert (line["rule"], line["test"], line["zone"]) == (2, "a", "app")
    if rule:
        assert line["passed_at"] is None
        assert line["reason"].startswith("rule 2:") and "SPEC v5.5 Stage 7 step 5" in line["reason"]


@pytest.mark.parametrize("v55", [False, True])
def test_touched_history_reruns_and_mixed_results_stay_failed(ports, tmp_path, v55):
    team = SimpleNamespace(dir=tmp_path, repo=tmp_path, v55=v55, notify=Mock())
    row = {
        "result": "fail",
        "seconds": 20,
        "tests": [{"name": "a", "result": "fail", "seconds": 7}, {"name": "b", "result": "fail", "seconds": 3}],
    }
    history = [{"commit": "P", "result": "pass", "tests": []}]
    with (
        patch.object(ports, "validation_rows", return_value=history),
        patch.object(subject, "changed_since", return_value=["src/a.py"], create=True),
        patch.object(subject, "touches_test", return_value=True, create=True),
        patch.object(subject, "rerun_alone", side_effect=["pass", "fail"], create=True) as retry,
        patch.object(ports, "validation_zone", return_value="app"),
        patch.object(subject, "load_average", return_value=1.2, create=True),
        patch.object(ports, "now", return_value="now"),
    ):
        assert subject.sort_failures(ports, team, {"path": tmp_path, "local": True}, "C", row) == ["a"]
    assert retry.call_count == 2
    assert [t["result"] for t in row["tests"]] == ["load", "fail"]
    assert row["result"] == "fail"
    assert not row.get("counted_as_passed", False)


@pytest.mark.parametrize("v55", [False, True])
def test_suite_is_never_sorted(ports, tmp_path, v55):
    team = SimpleNamespace(dir=tmp_path, repo=tmp_path, v55=v55, notify=Mock())
    row = {"result": "fail", "seconds": 20, "tests": [{"name": "suite", "result": "fail", "seconds": 7}]}
    with (
        patch.object(ports, "now", return_value="now"),
        patch.object(ports, "validation_rows", return_value=[]),
        patch.object(subject, "rerun_alone", create=True) as retry,
    ):
        assert subject.sort_failures(ports, team, {"path": tmp_path, "local": True}, "C", row) == []
    retry.assert_not_called()
    assert row["result"] == "fail"
    assert row["tests"][0]["result"] == "fail"


@pytest.mark.parametrize("v55", [False, True])
def test_third_sorted_load_requests_fix(ports, tmp_path, v55):
    team = SimpleNamespace(dir=tmp_path, repo=tmp_path, v55=v55, notify=Mock(), c=lambda key, default: default)
    log = tmp_path / "load-failures.jsonl"
    ports.files.write_text(log, '{"kind":"load failure","test":"a"}\n{"kind":"load failure","test":"a"}\n')
    row = {"result": "fail", "seconds": 20, "tests": [{"name": "a", "result": "fail", "seconds": 7}]}
    with (
        patch.object(ports, "validation_rows", return_value=[]),
        patch.object(subject, "rerun_alone", return_value="pass", create=True),
        patch.object(ports, "validation_zone", return_value="app"),
        patch.object(subject, "load_average", return_value=1.2, create=True),
        patch.object(ports, "now", return_value="now"),
    ):
        subject.sort_failures(ports, team, {"path": tmp_path, "local": True}, "C", row)
    assert team.notify.call_count == 1
    assert team.notify.call_args.args[0:2] == ("Coord-app", "REQUEST")
    assert team.notify.call_args.args[2].startswith("LOAD-FAILURE a | zone app |")
    assert any(json.loads(line)["kind"] == "fix request" for line in ports.files.read_text(log).splitlines())


@pytest.mark.parametrize("v55", [False, True])
def test_unrunnable_tier_is_real_without_check(ports, tmp_path, v55):
    team = SimpleNamespace(dir=tmp_path, repo=tmp_path, v55=v55, notify=Mock())
    row = {"result": "fail", "seconds": 20, "tests": [{"name": "a", "result": "fail", "seconds": 7}]}
    with (
        patch.object(ports, "validation_rows", return_value=[]),
        patch.object(ports, "check_at") as check,
        patch.object(ports, "validation_zone", return_value="app"),
        patch.object(ports, "now", return_value="now"),
    ):
        subject.sort_failures(ports, team, {"path": tmp_path, "local": True}, "C", row)
    check.assert_not_called()
    assert row["result"] == "fail"
    assert row["tests"][0]["result"] == "fail"
    assert json.loads(ports.files.read_text((tmp_path / "load-failures.jsonl")))["kind"] == "real failure"


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, validation_log, "validation_zone")
    isolate(monkeypatch, subject, 'check_at', 'now', 'ssh', 'tier_host', 'validation_rows', 'validation_zone')
