"""Review grant and test-status contracts."""
import datetime as dt
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))


@pytest.fixture(scope="module")
def zt():
    loader = importlib.machinery.SourceFileLoader("zone_tool_review_grant", str(ROOT / "bin" / "zone-tool"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


@pytest.fixture
def guards(zt, tmp_path, monkeypatch):
    monkeypatch.setattr(zt, "git_dir", lambda root: tmp_path)
    monkeypatch.setattr(zt, "now", lambda: dt.datetime.fromisoformat("2026-11-20T12:00:00+00:00"))
    monkeypatch.setenv("CODETEAM_SESSION", "Coord")
    return tmp_path / zt.GUARD_FILE


@pytest.fixture
def status(zt, tmp_path, monkeypatch, guards):
    monkeypatch.setattr(zt, "top", lambda: tmp_path)
    monkeypatch.setattr(zt, "snapshot", lambda root: "snapshot")
    monkeypatch.setattr(zt, "code_hash", lambda *args: "hash")
    return guards


@pytest.fixture
def pass_record(zt, tmp_path, status):
    rec = {"key": "k", "result": "PASS", "exit": 0, "hash": "hash",
           "time": "2026-11-14T12:00:00-06:00", "salt": ""}
    zt.record_path(tmp_path, "k").write_text(json.dumps(rec))


def test_review_grants_increment_and_log_each_grant(zt, tmp_path, guards):
    assert zt.cmd_grant([str(tmp_path), "review", "u", "--reason", "first"]) == 0
    assert zt.cmd_grant([str(tmp_path), "review", "u", "--reason", "second"]) == 0
    data = json.loads(guards.read_text())
    assert data["grants"]["review u"] == 2
    assert data["log"] == [
        {"time": "2026-11-20T12:00:00+00:00", "key": "review u", "reason": "first", "by": "Coord"},
        {"time": "2026-11-20T12:00:00+00:00", "key": "review u", "reason": "second", "by": "Coord"},
    ]


def test_review_grant_defaults_non_object_grants(zt, tmp_path, guards):
    guards.write_text(json.dumps({"grants": 5}))
    assert zt._guards_load(tmp_path)["grants"] == {}
    assert zt.cmd_grant([str(tmp_path), "review", "u", "--reason", "why"]) == 0
    data = json.loads(guards.read_text())
    assert data["grants"] == {"review u": 1}
    assert data["log"] == [
        {"time": "2026-11-20T12:00:00+00:00", "key": "review u", "reason": "why", "by": "Coord"},
    ]


def test_review_grant_defaults_non_list_log(zt, tmp_path, guards):
    guards.write_text(json.dumps({"log": "x"}))
    assert zt._guards_load(tmp_path)["log"] == []
    assert zt.cmd_grant([str(tmp_path), "review", "u", "--reason", "why"]) == 0
    data = json.loads(guards.read_text())
    assert data["grants"] == {"review u": 1}
    assert data["log"] == [
        {"time": "2026-11-20T12:00:00+00:00", "key": "review u", "reason": "why", "by": "Coord"},
    ]


def test_review_grant_message(zt, tmp_path, guards, capsys):
    assert zt.cmd_grant([str(tmp_path), "review", "u", "--reason", "why"]) == 0
    assert capsys.readouterr().out == f"granted one more review of u in {tmp_path.resolve()}: why\n"


def test_review_grant_normalizes_unit_whitespace(zt, tmp_path, guards):
    assert zt.cmd_grant([str(tmp_path), "review", "a  b", "--reason", "why"]) == 0
    assert json.loads(guards.read_text())["grants"] == {"review a b": 1}


@pytest.mark.parametrize("args", [
    ["review", "--reason", "why"],
    ["review", "u", "--reason", " "],
    ["review", "u"],
])
def test_invalid_review_grants_leave_existing_file_unchanged(zt, tmp_path, guards, args):
    guards.write_text(json.dumps({"checks": {}, "whole": {}, "grants": {"one pk/A": 1}, "log": []}))
    before = guards.read_text()
    with pytest.raises(SystemExit) as exc:
        zt.cmd_grant([str(tmp_path), *args])
    assert exc.value.code == 2
    assert guards.read_text() == before


def test_whole_run_grant_is_unchanged(zt, tmp_path, guards, capsys):
    assert zt.cmd_grant([str(tmp_path), "one", "pk/A", "--reason", "r"]) == 0
    data = json.loads(guards.read_text())
    assert data["grants"] == {"one pk/A": 1}
    assert data["log"] == [{"time": "2026-11-20T12:00:00+00:00", "key": "one pk/A", "reason": "r", "by": "Coord"}]
    assert capsys.readouterr().out == f"granted one more whole run of one pk/A in {tmp_path.resolve()}: r\n"


def test_missing_guards_include_empty_reviews_and_spent(zt, tmp_path, guards):
    assert zt._guards_load(tmp_path) == {
        "checks": {}, "whole": {}, "grants": {}, "log": [], "reviews": [], "spent": {},
    }


def test_old_guards_accept_review_grant_and_preserve_whole_grant(zt, tmp_path, guards):
    old = {"checks": {}, "whole": {}, "grants": {"one pk/A": 1}, "log": []}
    guards.write_text(json.dumps(old))
    assert zt._guards_load(tmp_path)["grants"] == {"one pk/A": 1}
    assert zt.cmd_grant([str(tmp_path), "review", "u", "--reason", "why"]) == 0
    data = json.loads(guards.read_text())
    assert data["grants"] == {"one pk/A": 1, "review u": 1}
    assert data["log"] == [{"time": "2026-11-20T12:00:00+00:00", "key": "review u", "reason": "why", "by": "Coord"}]


def test_status_prints_sorted_failures_findings_grants_and_spends_before_pass_record(zt, status, pass_record, capsys):
    status.write_text(json.dumps({
        "checks": {}, "whole": {}, "grants": {"review u1": 1, "review a": 1},
        "spent": {"review u1": 1, "review u2": 1},
        "reviews": [
            {"unit": "u1", "review": "counted", "verdict": "FAIL", "security": False, "time": "t1", "findings": [
                {"where": "bin/x:12", "reason": "code-wrong", "kind": None, "text": "off by one\nsee :14"},
                {"where": "bin/z:1", "reason": "missing", "kind": "test", "text": "missing test"},
            ]},
            {"unit": "u1", "review": "counted", "verdict": "PASS", "security": False, "time": "t2", "findings": []},
            {"unit": "u1", "review": "join", "verdict": "FAIL", "security": False, "time": "t3", "findings": [
                {"where": "bin/j:2", "reason": "code-wrong", "kind": None, "text": "join finding"},
            ]},
            {"unit": "u1", "review": "counted", "verdict": "FAIL", "security": False, "time": "t4", "findings": [
                {"where": "bin/x:4", "reason": "code-wrong", "kind": None, "text": "second failure"},
            ]},
            {"unit": "u1", "review": "counted", "verdict": "FAIL", "security": True, "time": "t5", "findings": [
                {"where": "bin/y:3", "reason": "code-wrong", "kind": "security", "severity": 2, "owner": "zone", "text": "token logged"},
            ]},
            {"unit": "u1", "review": "resume", "verdict": "FAIL", "security": True, "time": "t6", "findings": [
                {"where": "bin/s:6", "reason": "code-wrong", "kind": "security", "severity": 1, "owner": "zone", "text": "secret exposed"},
            ]},
            {"unit": "u1", "review": "resume", "verdict": "FAIL", "security": False, "time": "t7", "findings": [
                {"where": "bin/r:7", "reason": "code-wrong", "kind": None, "text": "resume finding"},
            ]},
            {"unit": "z", "review": "counted", "verdict": "PASS", "security": False, "time": "t8", "findings": []},
        ],
        "log": [
            {"time": "g1", "key": "review u1", "reason": "why", "by": "Coord"},
            {"time": "g2", "key": "review a", "reason": "extra", "by": "Lead"},
            {"time": "s1", "key": "review u1", "spent": True},
            {"time": "s2", "key": "review u2", "spent": True},
        ],
    }))
    assert zt.cmd_test_status([]) == 0
    assert capsys.readouterr().out == (
        "review a: 0 counted FAIL(s), 1 grant(s), 0 spent\n"
        "          grant g2 by Lead: extra\n"
        "review u1: 2 counted FAIL(s), 1 grant(s), 1 spent\n"
        "          FAIL t1 counted\n"
        "          | bin/x:12 Reason: code-wrong\n"
        "          |   off by one\n"
        "          |   see :14\n"
        "          | bin/z:1 Reason: missing Kind: test\n"
        "          |   missing test\n"
        "          FAIL t3 join (not counted)\n"
        "          | bin/j:2 Reason: code-wrong\n"
        "          |   join finding\n"
        "          FAIL t4 counted\n"
        "          | bin/x:4 Reason: code-wrong\n"
        "          |   second failure\n"
        "          FAIL t5 counted security (not counted)\n"
        "          | bin/y:3 Reason: code-wrong Kind: security Severity: 2 Owner: zone\n"
        "          |   token logged\n"
        "          FAIL t6 resume security (not counted)\n"
        "          | bin/s:6 Reason: code-wrong Kind: security Severity: 1 Owner: zone\n"
        "          |   secret exposed\n"
        "          FAIL t7 resume (not counted)\n"
        "          | bin/r:7 Reason: code-wrong\n"
        "          |   resume finding\n"
        "          grant g1 by Coord: why\n"
        "          spent s1\n"
        "review u2: 0 counted FAIL(s), 0 grant(s), 1 spent\n"
        "          spent s2\n"
        "PASS    11-14 12:00  matches current code  k\n"
    )


def test_status_prints_failures_without_test_records_and_returns_two(zt, status, capsys):
    status.write_text(json.dumps({"checks": {}, "whole": {}, "grants": {}, "spent": {}, "log": [], "reviews": [
        {"unit": "u", "review": "counted", "verdict": "FAIL", "security": False, "time": "t1", "findings": [
            {"where": "bin/x:1", "reason": "code-wrong", "kind": None, "text": "oops"},
        ]},
    ]}))
    assert zt.cmd_test_status([]) == 2
    assert capsys.readouterr().out == (
        "review u: 1 counted FAIL(s), 0 grant(s), 0 spent\n"
        "          FAIL t1 counted\n"
        "          | bin/x:1 Reason: code-wrong\n"
        "          |   oops\n"
        "no record: run make zone-test or make zone-test-one\n"
    )


def test_status_ignores_non_object_guard_file(zt, status, pass_record, capsys):
    status.write_text(json.dumps([1]))
    assert zt.cmd_test_status([]) == 0
    assert capsys.readouterr().out == "PASS    11-14 12:00  matches current code  k\n"


def test_status_skips_non_object_review_and_prints_good_review(zt, status, pass_record, capsys):
    status.write_text(json.dumps({"reviews": ["x", {
        "unit": "u", "review": "counted", "verdict": "FAIL", "security": False,
        "time": "t1", "findings": [{"where": "bin/x:1", "reason": "code-wrong", "kind": None, "text": "oops"}],
    }]}))
    assert zt.cmd_test_status([]) == 0
    assert capsys.readouterr().out == (
        "review u: 1 counted FAIL(s), 0 grant(s), 0 spent\n"
        "          FAIL t1 counted\n"
        "          | bin/x:1 Reason: code-wrong\n"
        "          |   oops\n"
        "PASS    11-14 12:00  matches current code  k\n"
    )


def test_status_skips_non_object_finding_and_prints_good_finding(zt, status, pass_record, capsys):
    status.write_text(json.dumps({"reviews": [{
        "unit": "u", "review": "counted", "verdict": "FAIL", "security": False, "time": "t1",
        "findings": ["text", {"where": "bin/x:1", "reason": "code-wrong", "kind": None, "text": "oops"}],
    }]}))
    assert zt.cmd_test_status([]) == 0
    assert capsys.readouterr().out == (
        "review u: 1 counted FAIL(s), 0 grant(s), 0 spent\n"
        "          FAIL t1 counted\n"
        "          | bin/x:1 Reason: code-wrong\n"
        "          |   oops\n"
        "PASS    11-14 12:00  matches current code  k\n"
    )


def test_status_old_guards_with_whole_grant_add_no_output(zt, status, pass_record, capsys):
    status.write_text(json.dumps({"checks": {}, "whole": {}, "grants": {"one pk/A": 1}, "log": [
        {"time": "g1", "key": "one pk/A", "reason": "why", "by": "Coord"},
    ]}))
    assert zt.cmd_test_status([]) == 0
    assert capsys.readouterr().out == "PASS    11-14 12:00  matches current code  k\n"


def test_status_git_dir_failure_still_prints_record(zt, status, pass_record, monkeypatch, capsys):
    def fail_git_dir(root):
        raise subprocess.CalledProcessError(128, ["git", "rev-parse"])

    monkeypatch.setattr(zt, "git_dir", fail_git_dir)
    assert zt.cmd_test_status([]) == 0
    assert capsys.readouterr().out == "PASS    11-14 12:00  matches current code  k\n"


def test_status_skips_non_string_review_units(zt, status, pass_record, capsys):
    status.write_text(json.dumps({"reviews": [
        {"unit": "u", "review": "counted", "verdict": "FAIL", "security": False,
         "time": "t1", "findings": [{"where": "bin/x:1", "reason": "code-wrong", "kind": None, "text": "oops"}]},
        {"unit": ["u"], "review": "counted", "verdict": "FAIL", "security": False, "time": "t2"},
        {"unit": 3, "review": "counted", "verdict": "FAIL", "security": False, "time": "t3"},
    ]}))
    assert zt.cmd_test_status([]) == 0
    assert capsys.readouterr().out == (
        "review u: 1 counted FAIL(s), 0 grant(s), 0 spent\n"
        "          FAIL t1 counted\n"
        "          | bin/x:1 Reason: code-wrong\n"
        "          |   oops\n"
        "PASS    11-14 12:00  matches current code  k\n"
    )


def test_review_grant_preserves_reviews_only_guard_file(zt, tmp_path, guards):
    guards.write_text(json.dumps({"reviews": [
        {"unit": "u", "review": "counted", "verdict": "FAIL", "security": False, "time": "t1", "findings": []},
    ]}))
    assert zt.cmd_grant([str(tmp_path), "review", "u", "--reason", "why"]) == 0
    data = json.loads(guards.read_text())
    assert data["grants"] == {"review u": 1}
    assert data["log"] == [
        {"time": "2026-11-20T12:00:00+00:00", "key": "review u", "reason": "why", "by": "Coord"},
    ]
    assert data["reviews"] == [
        {"unit": "u", "review": "counted", "verdict": "FAIL", "security": False, "time": "t1", "findings": []},
    ]


def test_review_grant_preserves_spent_only_guard_file(zt, tmp_path, guards):
    guards.write_text(json.dumps({"spent": {"review u": 1}}))
    assert zt.cmd_grant([str(tmp_path), "review", "u", "--reason", "why"]) == 0
    data = json.loads(guards.read_text())
    assert data["grants"] == {"review u": 1}
    assert data["log"] == [
        {"time": "2026-11-20T12:00:00+00:00", "key": "review u", "reason": "why", "by": "Coord"},
    ]
    assert data["spent"] == {"review u": 1}


def test_guards_load_adds_defaults_to_reviews_only_file(zt, tmp_path, guards):
    guards.write_text(json.dumps({"reviews": []}))
    assert zt._guards_load(tmp_path) == {
        "checks": {}, "whole": {}, "grants": {}, "log": [], "reviews": [], "spent": {},
    }


def test_guards_load_defaults_for_json_list(zt, tmp_path, guards):
    guards.write_text(json.dumps([1]))
    assert zt._guards_load(tmp_path) == {
        "checks": {}, "whole": {}, "grants": {}, "log": [], "reviews": [], "spent": {},
    }
