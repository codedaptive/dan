# codechi:test zit
"""Unit tests for the zone integration test command."""
import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest
from dan.landing.folders import checked_zit_partners, validation, zit
from dan.landing.folders.g4_pass_stands import g4_pass_stands
from dan.landing.landing import zone_integration_steps
from dan.fakes.team import RequestTeam
from dan.model.errors import JjError
from dan.model.process import Result
from dan.paths.fault_log import fault_log_path
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


@pytest.mark.parametrize("reason", [pytest.param(
    "REFUSED: the type-check failed; fix it and run again", id="refused")])
def test_zit_passes_prints_refusal(monkeypatch, tmp_path, capsys, reason):
    ports = folder_case(no_check_judge=lambda team, zone, files, then: then)
    isolate(monkeypatch, validation, "no_check_judge", "run_steps", "team_env", "zone_tests")
    isolate(monkeypatch, zone_integration_steps, "zone_tests")
    repo = tmp_path / "repo"
    ports.files.ensure_folder(repo)
    team = SimpleNamespace(m={}, zones={"land": []}, repo=repo, c=lambda key, default: default)
    ports.zone_tests = Mock(return_value=[("tests land", "test command")])
    ports.team_env = Mock(return_value={"GROUP": "integration"})
    monkeypatch.setattr(validation, "zit_slow_tests", Mock())

    def run(*args, **kwargs):
        ports.files.write(tmp_path / "refused.log", reason + "\n")
        record = tmp_path / ".test-record-refused.json"
        ports.files.write(record, json.dumps({"key": "land integration", "result": "REFUSED", "reason": reason,
                                             "exit": 2, "log": "refused.log", "tail": reason,
                                             "counts": [], "failing_files": []}))
        ports.files.set_times(record, (2000000000, 2000000000))
        kwargs["on_result"]({"name": "tests land", "outcome": "FAIL", "records": [record.name]})
        return False, ["FAIL steps"]

    ports.run_steps = Mock(side_effect=run)
    ids = []
    assert validation.zit_passes(ports, team, tmp_path, "land", failed=ids) is False
    assert ids == []
    assert capsys.readouterr() == ("FAIL steps\n  ran land integration:\n"
                                  "    REFUSED: the type-check failed; fix it and run again\n", "")


@pytest.mark.parametrize("shape", ["record", "no-record", "mixed"])
def test_cmd_zit_refusal_is_tool_fault(capsys, shape):
    ports = folder_case(here=Path("/bin"), home=Path("/home/test"), zone_set=lambda *_: None)
    team = RequestTeam(ports)
    team.zones = {"orc": []}
    team.m = {"lanes": [{"name": "orc", "test": "test command"}]}
    folder = team.root / "zwt" / "orc"
    ports.files.ensure_folder(folder)
    if shape == "mixed":
        team.zones = {"orc": ["refused", "failed"]}
        team.m = {"lanes": [{"name": "orc"}]}
        for name in ("refused", "failed"):
            ports.files.ensure_folder(folder / name / "tests")
            ports.files.write(folder / name / "tests" / "test_a.py", "")
    ports.git_history.log = Mock(return_value=[])
    ports.history.zit_lock = Mock(return_value=nullcontext())
    ports.history.widen_folder = Mock()
    ports.history_report = Mock(return_value=SimpleNamespace(stdout="candidate\n"))
    reason = "the type-check failed; fix it and run again"
    record = folder / ".test-record-refused.json"

    def shell(call):
        if shape == "mixed" and "DIR=failed" in call.argv[-1]:
            failed_record = folder / ".test-record-failed.json"
            ports.files.write(folder / "failed.log", "FAILED tests/x.py::test_y - AssertionError\n")
            ports.files.write(failed_record, json.dumps({"key": "failed integration", "result": "FAIL",
                                                       "log": "failed.log", "counts": [], "failing_files": []}))
            return 0, Result(1, f"zone-test: FAIL (exit 1); record {failed_record}\n".encode())
        if shape in ("record", "mixed"):
            ports.files.write(record, json.dumps({"key": "orc integration", "result": "REFUSED",
                                                  "reason": "REFUSED: " + reason, "exit": 2,
                                                  "log": "refused.log", "tail": reason,
                                                  "counts": [], "failing_files": []}))
            output = f"zone-test: REFUSED (exit 2); record {record}\n"
        else:
            output = f"zone-test: REFUSED: {reason}\n"
        return 0, Result(2 if shape in ("record", "mixed") else 5, output.encode())

    ports.proc.programs["tmutil"] = lambda _: (0, Result(0))
    ports.proc.programs["/bin/sh"] = shell
    with pytest.raises(SystemExit) as failure:
        zit.cmd_zit(ports, team, SimpleNamespace(zone="orc", fresh=False))
    assert failure.value.code == 3
    output = capsys.readouterr().out
    causes = [line for line in output.splitlines() if line.startswith("zit orc: FAIL: ")]
    assert len(causes) == 1 and reason in causes[0]
    log = team.dir / "landed.log"
    rows = [json.loads(line) for line in ports.files.read_text(log).splitlines()] if ports.files.exists(log) else []
    verdicts = [row for row in rows if row.get("zit") == "zone/orc" and "passed" in row]
    if shape == "mixed":
        assert len(verdicts) == 1 and verdicts[0]["passed"] is False
        assert "tests/x.py::test_y" in causes[0]
    else:
        assert verdicts == []
    assert len(team.notifications) == 1
    to, kind, message = team.notifications[0]
    assert (to, kind) == ("creator", "NOTE")
    assert "tool fault at" in message and reason in message


@pytest.mark.parametrize("failure", ["widen-busy", "widen-other"])
def test_zit_folder_refresh_waits_outside_lock(monkeypatch, capsys, failure):
    ports = folder_case(now=lambda: "now", zone_set=lambda team, zone: None)
    team = RequestTeam(ports)
    team.zones = {"z": []}
    team.log = Mock()
    folder = Path("zone-folder")
    events = []
    error = JjError("list failed" if failure == "widen-other" else "ccwuji folder busy")
    if failure != "widen-other":
        error.answer = {"verb": "folder", "ok": False, "outcome": "busy", "exit": 4,
                        "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242"]}
    lock = MagicMock()
    lock.__enter__.side_effect = lambda: events.append("enter")
    lock.__exit__.side_effect = lambda *args: events.append("exit")
    first = True
    waits = []

    def widen(_folder, paths, *, wait=True):
        nonlocal first
        assert wait is False
        events.append("widen")
        if first and failure in ("widen-busy", "widen-other"):
            first = False
            raise error
        return ()

    def widen_for_run(_folder, paths, *, wait=True):
        nonlocal first
        waits.append(("widen_for_run", wait))
        events.append("widen_for_run")
        if wait is False and first and failure == "widen_for_run-busy":
            first = False
            raise error
        return ()

    def narrow(_folder, *, wait=True):
        nonlocal first
        waits.append(("narrow", wait))
        events.append("narrow")
        if wait is False and first and failure == "narrow-busy":
            first = False
            raise error
        return ()

    put = Mock()
    monkeypatch.setattr(validation, "standing_zit_pass", Mock(return_value=None))

    sleep = Mock(side_effect=lambda *_: events.append("sleep"))
    ccjin = failure in ("widen_for_run-busy", "narrow-busy")
    run = Mock(side_effect=lambda *args, **_: events.append("run") or (0 if ccjin else True))
    monkeypatch.setattr(zit, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(zit, "zone_folder_paths", Mock(return_value=["app"]))
    monkeypatch.setattr(validation, "zit_passes", run)
    monkeypatch.setattr(ports.clock, "sleep", sleep)
    ports.history.zit_lock = Mock(return_value=lock)
    ports.history.widen_folder = widen
    ports.history.widen_for_run = widen_for_run
    ports.history.narrow_folder = narrow
    ports.history_report = Mock(side_effect=lambda args, *a, **kw: SimpleNamespace(
        stdout="" if args[0] == "status" else "old-tip\n"))
    monkeypatch.setattr(ports.history.wuji, "refresh", put)

    exit_code = None
    try:
        zit.cmd_zit(ports, team, SimpleNamespace(zone="z", fresh=False))
    except SystemExit as exc:
        exit_code = exc.code
    out, err = capsys.readouterr()
    put.assert_not_called()
    if ccjin:
        assert waits == ([('widen_for_run', False), ('narrow', False), ('narrow', False)]
                         if failure == "narrow-busy" else
                         [('widen_for_run', False), ('widen_for_run', False), ('narrow', False)])
    if failure == "narrow-busy":
        assert exit_code is None
        assert out == "zit z: PASS\n"
        assert events == ["enter", "widen", "widen_for_run", "run", "narrow", "exit", "sleep", "enter", "narrow", "exit"]
        sleep.assert_called_once()
        return
    if failure == "widen_for_run-busy":
        assert exit_code is None
        assert out == "zit z: PASS\n"
        assert events == ["enter", "widen", "widen_for_run", "exit", "sleep", "enter", "widen",
                          "widen_for_run", "run", "narrow", "exit"]
        sleep.assert_called_once()
        return
    if failure == "widen-other":
        assert exit_code == 1
        assert (out, err) == ("", "zit z: list failed\n")
        assert events == ["enter", "widen", "exit"]
        sleep.assert_not_called()
        run.assert_not_called()
        return
    assert exit_code is None
    assert out == "zit z: PASS\n"
    assert len(err.splitlines()) == 1
    assert "folders.lock" in err and "zit z" in err
    sleep.assert_called_once()
    assert events == ["enter", "widen", "exit", "sleep", "enter", "widen", "run", "exit"]


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, validation, 'now')
    isolate(monkeypatch, zit, 'now')


@pytest.mark.parametrize(
    "answer,expected,stderr_line",
    [
        (
            {"exit": 1, "tests": [
                {"test": "zeta", "result_id": "1", "outcome": "fail", "answered": True, "disputed": False},
                {"test": "alpha", "result_id": "2", "outcome": "error", "answered": True, "disputed": False},
                {"test": "middle", "result_id": "3", "outcome": "pass", "answered": True, "disputed": True},
            ]},
            "zit app: FAIL: failing: alpha, middle, zeta\n", None,
        ),
        ({"exit": 3, "refusal": "missing index"},
         "zit app: FAIL: Jin refused: missing index\n", None),
        (
            {"exit": 1, "remaining": 2, "findings": ["inventory incomplete", "other"],
             "feedback": ["fallback"], "tests": [
                 {"test": "pending", "result_id": None, "outcome": "unproven", "answered": False,
                  "disputed": False},
             ]},
            "zit app: FAIL: Jin exit 1, 2 remaining: inventory incomplete\n",
            "Jin exit 1, 2 remaining: inventory incomplete",
        ),
    ],
    ids=["failing-tests", "jin-refused", "remaining"],
)
def test_zit_names_failure(monkeypatch, capsys, answer, expected, stderr_line):
    folder = Path("zone-folder")
    ports = folder_case(here=Path("/bin"), zone_set=lambda *_: {"members": [{"zone": "app"}, {"zone": "web"}]})
    team = RequestTeam(ports)
    team.m = {"land": {"jin": 2}, "env": {"TMPDIR": "/tmp"}}
    ports.jin = SimpleNamespace(prove=Mock(return_value={
        "exit": 0, "inventory": 0, "answered": 0, "ran": 0, "remaining": 0,
        "tests": [], "refusal": None, "findings": [], "feedback": [], **answer,
    }))
    ports.history.zit_lock = lambda *_: nullcontext()

    def refresh(path, partners, *, wait):
        if partners:
            return "merge-tip", (("web", "web-tip"),)

    ports.history.refresh_with = refresh
    ports.history_report = Mock(return_value=SimpleNamespace(stdout="app-tip\n"))
    monkeypatch.setattr(zit, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(checked_zit_partners, "unjoined_partner_refusal", Mock(return_value=None))
    with pytest.raises(SystemExit) as failure:
        zit.cmd_zit(ports, team, SimpleNamespace(zone="app", fresh=False))
    assert failure.value.code == 3
    out, err = capsys.readouterr()
    assert out == expected
    if stderr_line is not None:
        assert stderr_line in err.splitlines()


@pytest.mark.parametrize("jin,files,exit_code,output", [
    pytest.param(True, ["tests/integration/test_x.py"], 3,
                 "zit app: FAIL: holds integration test file tests/integration/test_x.py and selects no zone check; "
                 "the zone needs a zone check for its tests\n", id="jin-integration"),
    pytest.param(True, ["tests/test_x.py"], None,
                 "zit app: no zone integration tests\nzit app: PASS\n", id="jin-unit-only"),
    pytest.param(True, ["lib/x.py"], None,
                 "zit app: no zone integration tests\nzit app: PASS\n", id="jin-no-test-file"),
    pytest.param(False, ["tests/integration/test_x.py"], 3,
                 "zit app: FAIL: holds integration test file tests/integration/test_x.py and selects no zone check; "
                 "the zone needs a zone check for its tests\n", id="plain-integration"),
])
def test_zit_no_tests_checks_zone_integration_tests(capsys, jin, files, exit_code, output):
    ports = folder_case(here=Path("/bin"), zone_set=lambda *_: {"members": [{"zone": "app", "wo": "APP"},
                                                                          {"zone": "web", "wo": "WEB"}]})
    team = RequestTeam(ports)
    team.m = {"land": {"jin": 2 if jin else 1}, "env": {"TMPDIR": "/tmp"}}
    team.zones = {"app": []}
    ports.files.ensure_folder(team.root / "zwt" / "app")
    ports.tree_files = Mock(return_value=files)
    ports.jin = SimpleNamespace(prove=Mock(return_value={
        "exit": 0, "inventory": 0, "answered": 0, "ran": 0, "remaining": 0,
        "tests": [], "refusal": None, "findings": [], "feedback": [],
    }))
    ports.history.zit_lock = lambda *_: nullcontext()
    ports.history.refresh_with = lambda path, partners, *, wait: ("merge-tip", (("web", "web-tip"),)) if partners else None
    ports.history_report = Mock(return_value=SimpleNamespace(stdout="app-tip\n"))
    actual_exit = None
    try:
        zit.cmd_zit(ports, team, SimpleNamespace(zone="app", fresh=False))
    except SystemExit as failure:
        actual_exit = failure.code
    assert actual_exit == exit_code
    assert capsys.readouterr().out == output


@pytest.mark.parametrize("result,jin", [
    ("pass", False), ("fail", False), ("error", False),
    ("restore-refused", False), ("restore-waits", False),
    pytest.param("restore-waits-past-deadline", False, id="restore-waits-past-deadline"),
    pytest.param("restore-ends-at-set-deadline", False, id="restore-ends-at-set-deadline"),
    pytest.param("bad-deadline", False, id="bad-deadline"),
    pytest.param("restore-refused", True, id="jin-restore-refused"),
    pytest.param("restore-waits", True, id="jin-restore-waits"),
])
def test_set_refresh_and_restore_hold_one_lock(monkeypatch, result, jin, capsys):
    from contextlib import contextmanager

    folder = Path("zone-folder")
    members = [{"zone": zone} for zone in ("web", "app", "db")]
    ports = folder_case(here=Path("/bin"), home=Path("/home/test"), zone_set=lambda *_: dict(members=members))
    team = RequestTeam(ports)
    deadline = 60 if result == "restore-ends-at-set-deadline" else 1800
    if result == "restore-ends-at-set-deadline":
        team.m.setdefault("land", {})["lock_wait_deadline_s"] = deadline
    if result == "bad-deadline":
        team.m.setdefault("land", {})["lock_wait_deadline_s"] = "soon"
    events = []
    restore_count = 0

    @contextmanager
    def lock(repo, bookmark):
        assert (repo, bookmark) == (team.repo, "zone/app")
        events.append("lock")
        try:
            yield
        finally:
            events.append("unlock")

    def refresh(path, partners, *, wait):
        nonlocal restore_count
        assert path == folder and not wait
        if partners:
            assert partners == ["web", "db"]
            events.append("merge")
            return "merge-tip", (("web", "w"), ("db", "d"))
        events.append("restore")
        restore_count += 1
        if result == "restore-refused":
            raise JjError("cannot restore")
        if result == "restore-waits-past-deadline" and restore_count in (900, 902):
            fault_log = fault_log_path(ports.home)
            lines = ports.files.read_text(fault_log).splitlines() if ports.files.exists(fault_log) else []
            if restore_count == 900:
                assert lines == []
            else:
                assert len(lines) == 1 and "folders.lock is held by pid 5151" in lines[0]
        if (result in ("restore-waits", "bad-deadline") and restore_count == 1 or
                result == "restore-waits-past-deadline" and restore_count <= 902 or
                result == "restore-ends-at-set-deadline" and restore_count <= 30):
            pid = 4242 if ports.clock.monotonic() < deadline else 5151
            error = JjError("lock held")
            error.answer = {"verb": "folder", "ok": False, "outcome": "busy", "exit": 4,
                            "lines": [f"the lock /repo/.git/wuji/locks/folders.lock is held by pid {pid}"]}
            raise error

    def run(bundle, owner, path, zone, merge, **_):
        assert (bundle, owner, path, zone, merge) == (ports, team, folder, "app", "merge-tip")
        events.append("test")
        if result == "error":
            raise ValueError("suite error")
        return result != "fail"

    ports.history.zit_lock = lock
    ports.history.refresh_with = refresh
    ports.history_report = Mock(return_value=SimpleNamespace(stdout="app-tip\n"))
    monkeypatch.setattr(zit, "existing_zone_folder", Mock(return_value=folder))
    monkeypatch.setattr(checked_zit_partners, "unjoined_partner_refusal", Mock(return_value=None))
    if jin:
        team.m = {"land": {"jin": 2}, "env": {"TMPDIR": "/tmp"}}
        answer = {"exit": 0, "inventory": 0, "answered": 0, "ran": 0, "remaining": 0,
                  "tests": [], "refusal": None, "findings": [], "feedback": []}
        ports.jin = SimpleNamespace(prove=Mock(side_effect=lambda *args, **kwargs: events.append("test") or answer))
        ports.tree_files = Mock(return_value=[])
    else:
        monkeypatch.setattr(zit, "plain_zit_run", run)
    args = SimpleNamespace(zone="app", fresh=False)
    if result in ("restore-refused", "restore-waits", "restore-waits-past-deadline",
                  "restore-ends-at-set-deadline"):
        exit_code = None
        try:
            zit.cmd_zit(ports, team, args)
        except SystemExit as failure:
            exit_code = failure.code
        assert exit_code == (5 if result == "restore-refused" else None)
        out = capsys.readouterr().out
        prefix = "zit app: no zone integration tests\n" if jin else ""
        if result == "restore-refused":
            assert out == prefix + "zit app: REFUSED: zone folder not brought back to its zone: cannot restore\n"
        else:
            assert out == prefix + "zit app: PASS\n"
        log = team.dir / "landed.log"
        rows = [json.loads(line) for line in ports.files.read_text(log).splitlines()]
        verdicts = [row for row in rows if row.get("zit") == "zone/app" and "passed" in row]
        assert len(verdicts) == 1 and verdicts[0]["passed"] is True
        assert verdicts[0]["tip"] == "app-tip"
        assert g4_pass_stands(ports, team, "app", "app-tip") == verdicts[0]
        if result == "restore-waits-past-deadline":
            assert restore_count == 903 and ports.clock.monotonic() == 1804
        if result == "restore-ends-at-set-deadline":
            assert restore_count == 31 and ports.clock.monotonic() == 60
        fault_log = fault_log_path(ports.home)
        lines = ports.files.read_text(fault_log).splitlines() if ports.files.exists(fault_log) else []
        if result == "restore-refused":
            assert len(lines) == 1 and "zone folder not brought back to its zone" in lines[0]
        elif result == "restore-waits":
            assert lines == []
        elif result == "restore-ends-at-set-deadline":
            assert len(lines) == 1 and "folders.lock is held by pid 4242" in lines[0]
        else:
            assert len(lines) == 1 and "folders.lock is held by pid 5151" in lines[0]
            assert "pid 4242" not in lines[0]
    elif result == "bad-deadline":
        exit_code = None
        try:
            zit.cmd_zit(ports, team, args)
        except SystemExit as failure:
            exit_code = failure.code
        except Exception as failure:
            exit_code = failure
        assert exit_code == 5
        assert capsys.readouterr().out == (
            "zit app: REFUSED: manifest key [land] lock_wait_deadline_s must be a number of seconds, got 'soon'\n"
        )
        log = team.dir / "landed.log"
        rows = [json.loads(line) for line in ports.files.read_text(log).splitlines()] if ports.files.exists(log) else []
        assert not [row for row in rows if row.get("zit") == "zone/app" and "passed" in row]
    elif result == "pass":
        zit.cmd_zit(ports, team, args)
        assert "zit app: PASS" in capsys.readouterr().out
    elif result == "error":
        with pytest.raises(SystemExit) as failure:
            zit.cmd_zit(ports, team, args)
        assert failure.value.code == 1
        assert "zit app: suite error" in capsys.readouterr().err
    else:
        with pytest.raises(SystemExit) as failure:
            zit.cmd_zit(ports, team, args)
        assert failure.value.code == 3
        assert capsys.readouterr().out == "zit app: FAIL: zone integration steps did not pass\n"
    expected_events = [] if result == "bad-deadline" else ["lock", "merge", "test", "restore", "unlock"]
    if result in ("restore-waits", "restore-waits-past-deadline", "restore-ends-at-set-deadline"):
        expected_events += ["lock", "restore", "unlock"] * (restore_count - 1)
    assert events == expected_events
