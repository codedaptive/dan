#!/opt/homebrew/bin/python3 -u
# codechi:test zit
"""Stage 6 names failing zones and tests from the kept log, locally or on the validation machine.
ssh, findings and the kept log are faked; no process starts. The cases that run the remote grep and tail in a real
/bin/sh are in tests/integration/land-failing-tests.py."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.landing.validation import outcomes
from dan.landing.validation.findings import open_validation_finding
from dan.model.errors import ProcessError
from dan.landing.validation import findings as validation_findings
from dan.testing.landing_jobs import isolate
from dan.testing.validation import validation_inputs

TEAM = SimpleNamespace()


def rows(res, local=False, findings=()):
    ports = validation_inputs(all_findings=lambda _: list(findings))
    with patch.object(outcomes, "ssh", side_effect=AssertionError("pass ssh")):
        return outcomes.validation_test_rows(ports, TEAM, {"local": local, "host": "val"}, "c" * 40, res)


def test_a_pass_reads_no_remote_log():
    out = rows({"result": "pass", "tail": ""})
    assert [t["name"] for t in out] == ["suite"]


def test_a_local_tier_reads_no_remote_log():
    assert [t["name"] for t in local_rows({"result": "fail", "tail": "FAILED ZONES: zone"})] == ["zone"]


def test_an_unreachable_machine_falls_back_to_the_tail():
    def broken(ports, a, cmd, timeout=None, input=None):
        raise ProcessError(cmd, timeout=timeout)
    ports = validation_inputs(all_findings=lambda _: [])
    with patch.object(outcomes, "ssh", broken):
        out = outcomes.validation_test_rows(ports, TEAM, {"host": "val"}, "c" * 40, {"result": "fail", "tail": "FAILED ZONES: A"})
    assert [t["name"] for t in out] == ["A"] and "failing" not in out[0]


VITEST = (" FAIL   engine  __tests__/daemon-older-version.test.ts > a launcher > never stops a server from a newer install\n"
          " FAIL  src/broken.test.ts [ src/broken.test.ts ]\n")
LOCAL_LOG = "~/land-check-logs/" + "c" * 40 + ".log"


def local_rows(res, log="", findings=()):
    ports = validation_inputs(all_findings=lambda _: list(findings))
    with patch.object(outcomes, "kept_failure_lines", return_value=log), \
            patch.object(outcomes, "ssh", side_effect=AssertionError("local ssh")):
        return outcomes.validation_test_rows(ports, TEAM, {"local": True}, "c" * 40, res)


def test_team_vitest_failures_become_file_rows():
    assert outcomes.validation_tests({"result": "fail", "tail": VITEST}, None, []) == [
        {"name": "__tests__/daemon-older-version.test.ts", "result": "fail", "seconds": None,
         "failing": ["__tests__/daemon-older-version.test.ts > a launcher > never stops a server from a newer install"]},
        {"name": "src/broken.test.ts", "result": "fail", "seconds": None, "failing": []}]


def test_team_hung_vitest_keeps_suite():
    assert outcomes.validation_tests({"result": "hung", "seconds": 30, "tail": VITEST}, None, []) == [
        {"name": "__tests__/daemon-older-version.test.ts", "result": "fail", "seconds": None,
         "failing": ["__tests__/daemon-older-version.test.ts > a launcher > never stops a server from a newer install"]},
        {"name": "src/broken.test.ts", "result": "fail", "seconds": None, "failing": []},
        {"name": "suite", "result": "hung", "seconds": 30}]


def test_failed_zones_take_precedence_over_vitest_files():
    assert outcomes.validation_tests({"result": "fail", "tail": VITEST + "FAILED ZONES: core\n"}, None, []) == [
        {"name": "core", "result": "fail", "seconds": None}]


def test_local_failed_log_supplies_files_and_preserves_each_files_tests():
    assert local_rows({"result": "fail", "tail": "last line"}, VITEST) == [
        {"name": "__tests__/daemon-older-version.test.ts", "result": "fail", "seconds": None,
         "failing": ["__tests__/daemon-older-version.test.ts > a launcher > never stops a server from a newer install"],
         "log": LOCAL_LOG},
        {"name": "src/broken.test.ts", "result": "fail", "seconds": None, "failing": [], "log": LOCAL_LOG}]


def test_local_hung_log_adds_log_to_suite_and_files_not_passes():
    findings = [{"state": "open", "by": "validation", "test": "src/old.test.ts"}]
    assert local_rows({"result": "hung", "seconds": 30, "tail": ""}, VITEST, findings=findings) == [
        {"name": "__tests__/daemon-older-version.test.ts", "result": "fail", "seconds": None,
         "failing": ["__tests__/daemon-older-version.test.ts > a launcher > never stops a server from a newer install"],
         "log": LOCAL_LOG},
        {"name": "src/broken.test.ts", "result": "fail", "seconds": None, "failing": [], "log": LOCAL_LOG},
        {"name": "src/old.test.ts", "result": "pass", "seconds": None},
        {"name": "suite", "result": "hung", "seconds": 30,
         "failing": ["__tests__/daemon-older-version.test.ts > a launcher > never stops a server from a newer install"],
         "log": LOCAL_LOG}]


def test_local_pass_does_not_read_failure_log():
    ports = validation_inputs(all_findings=lambda _: [])
    with patch.object(outcomes, "kept_failure_lines", side_effect=AssertionError("pass read a log")), \
            patch.object(outcomes, "ssh", side_effect=AssertionError("local ssh")):
        assert outcomes.validation_test_rows(ports, TEAM, {"local": True}, "c" * 40,
                                       {"result": "pass", "seconds": 4}) == [
            {"name": "suite", "result": "pass", "seconds": 4}]


def test_finding_and_notice_name_failing_tests_and_log():
    cases = [({"name": "AriaMcpKit", "failing": ["dreaming::x"]}, "; failing tests: dreaming::x"),
             ({"name": "core", "failing": ["a::b"], "log": LOCAL_LOG}, "; failing tests: a::b; log: " + LOCAL_LOG),
             ({"name": "core"}, None)]
    for row, tail in cases:
        sent, saved = [], []
        team = SimpleNamespace(m={}, c=lambda k, d: d, notify=lambda *a: sent.append(a), manifest="m.toml",
                               dir=Path("/team/land"),
                               landing="landing", zones={row["name"]: [row["name"]]})
        ports = validation_inputs(load_findings=lambda *_: [],
                                  save_findings=lambda team, feature, items: saved.extend(items))
        open_validation_finding(ports, team, "c" * 40, {**row, "result": "fail"}, "now")
        assert saved[0]["zone"] == row["name"], saved
        if tail is None:
            assert saved[0]["what"] == "core fails in validation at C cccccccccc", saved
        else:
            assert saved[0]["what"].endswith(tail), saved
            assert tail in sent[0][2], sent


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, validation_findings, 'all_findings', 'load_findings', 'save_findings')
    isolate(monkeypatch, outcomes, 'all_findings')
