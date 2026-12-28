# codechi:test zut
from pathlib import Path

import pytest

from dan.failures.format_fault_line import format_fault_line
from dan.failures.raise_repeated_fault import raise_repeated_fault
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.model.fault_record import FaultRecord


ORCHESTRATOR = "Sample coordinator"


@pytest.mark.parametrize("seed,now,reason,tool,owner,team,recipients,expected", [
    pytest.param(((9400, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (10000, "ccjin", "1", "lock-wait", "/w/team-mine/two", 0)),
                 10000, "lock-wait", "ccdan", "Dan", "team-mine", [ORCHESTRATOR], True, id="twice-in-window"),
    pytest.param(((9400, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (10000, "ccjin", "1", "lock-wait", "/w/team-mine/two", 0)),
                 10000, "lock-wait", "mystery", "Dan", "team-mine", [ORCHESTRATOR], True, id="unknown-owner"),
    pytest.param(((6340, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (10000, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0)),
                 10000, "lock-wait", "ccdan", "Dan", "team-mine", [], False, id="sixty-one-minutes-apart"),
    pytest.param(((9400, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (10000, "ccdan", "1", "unreadable-record", "/w/team-mine/one", 0)),
                 10000, "lock-wait", "ccdan", "Dan", "team-mine", [], False, id="different-reasons"),
    pytest.param(((8800, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (9400, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (10000, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0)),
                 10000, "lock-wait", "ccdan", "Dan", "team-mine", [], False, id="three-in-window"),
    pytest.param(((9400, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (10000, "ccdan", "1", "unreadable-record", "/w/team-mine/one", 0)),
                 10000, "unreadable-record", "ccdan", "Dan", "team-mine", [], False, id="other-reason-once"),
    pytest.param((), 10000, "lock-wait", "ccdan", "Dan", "team-mine", [], False, id="missing-log"),
    pytest.param(((6400, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (10000, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0)),
                 10000, "lock-wait", "ccdan", "Dan", "team-mine", [ORCHESTRATOR], True,
                 id="inclusive-window-boundaries"),
    pytest.param(((10000, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (10001, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0)),
                 10000, "lock-wait", "ccdan", "Dan", "team-mine", [], False, id="future-record-excluded"),
    pytest.param(((9400, "ccdan", "1", "lock-wait", "/w/team-other/one", 0),
                  (10000, "ccdan", "1", "lock-wait", "/w/team-other/two", 0)),
                 10000, "lock-wait", "ccdan", "Dan", "team-mine", [], False, id="foreign-team"),
    pytest.param(((9400, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (10000, "ccdan", "1", "lock-wait", "/w/team-mine/two", 0)),
                 10000, "lock-wait", "ccdan", "Dan", None, [ORCHESTRATOR], True, id="no-team-counts-team-folders"),
    pytest.param(((9400, "ccdan mail-forward", "1", "forward-failed", "/h/outbox/a", 0),
                  (10000, "ccdan mail-forward", "1", "forward-failed", "/h/outbox/b", 0)),
                 10000, "forward-failed", "ccdan mail-forward", "Dan", None, [ORCHESTRATOR], True,
                 id="no-team-tool-twice"),
    pytest.param(((9400, "ccjin", "1", "forward-failed", "/h/outbox/a", 0),
                  (10000, "ccdan mail-forward", "1", "forward-failed", "/h/outbox/b", 0)),
                 10000, "forward-failed", "ccdan mail-forward", "Dan", None, [], False, id="no-team-other-tool"),
    pytest.param(((9400, "ccdan mail-forward", "1", "forward-failed", "/h/outbox/a", 0),
                  (10000, "ccdan mail-forward", "1", "unreadable-record", "/h/outbox/b", 0)),
                 10000, "forward-failed", "ccdan mail-forward", "Dan", None, [], False, id="no-team-mixed-reasons"),
    pytest.param(((9400, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (9410, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (13005, "ccdan", "1", "lock-wait", "/w/team-mine/two", 0)),
                 13005, "lock-wait", "ccdan", "Dan", "team-mine", [], False,
                 id="further-line-within-hour-of-alert"),
    pytest.param(((9400, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (9410, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (13010, "ccdan", "1", "lock-wait", "/w/team-mine/two", 0)),
                 13010, "lock-wait", "ccdan", "Dan", "team-mine", [ORCHESTRATOR], True,
                 id="realert-at-hour-boundary"),
    pytest.param(((9400, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (9410, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (9420, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (9430, "ccdan", "1", "lock-wait", "/w/team-mine/one", 0),
                  (13015, "ccdan", "1", "lock-wait", "/w/team-mine/two", 0)),
                 13015, "lock-wait", "ccdan", "Dan", "team-mine", [ORCHESTRATOR], True, id="realert-after-hour"),
])
def test_raise_repeated_fault(seed, now, reason, tool, owner, team, recipients, expected):
    clock = FakeClock(now)
    files = FakeFiles(clock=clock)
    log = Path("/h/.local/state/code-chi/tool-faults.log")
    for fields in seed:
        files.ensure_folder(log.parent)
        files.append(log, format_fault_line(FaultRecord(*fields)), mode=0o600, locked=True)
    sent = []
    result = raise_repeated_fault(files, clock, log, reason, ORCHESTRATOR,
                                  lambda recipient, body: sent.append((recipient, body)), tool=tool, team=team)
    assert result is expected
    assert [recipient for recipient, body in sent] == recipients
    assert all(reason in body and body.endswith(f"; owner {owner}") for recipient, body in sent)


@pytest.mark.parametrize("seed,target,expected", [
    pytest.param(((9400, "prior", None), (10001, "b", None), (10000, "a", None)), 2, False, id="inversion-prior-a"),
    pytest.param(((9400, "prior", None), (10001, "b", None), (10000, "a", None)), 1, True, id="inversion-prior-b"),
    pytest.param(((10001, "b", None), (10000, "a", None)), 1, True, id="inversion-no-prior-a"),
    pytest.param(((10001, "b", None), (10000, "a", None)), 0, False, id="inversion-no-prior-b"),
    pytest.param(((9400, "prior", None), (10000, "same", "a"), (10000, "same", "b")), 2, False, id="identical-b"),
    pytest.param(((9400, "prior", None), (10000, "same", "a"), (10000, "same", "b")), 1, True, id="identical-a"),
    pytest.param(((9400, "prior", None), (10000, "a", None)), -1, False, id="record-not-in-log"),
])
def test_raise_repeated_fault_for_record(seed, target, expected):
    clock = FakeClock(10001)
    files = FakeFiles(clock=clock)
    log = Path("/h/.local/state/code-chi/tool-faults.log")
    files.ensure_folder(log.parent)
    records = [FaultRecord(t, "ccdan", "1", "lock-wait", f"/w/team-mine/{folder}", 0,
                           **({"id": identity} if identity is not None else {})) for t, folder, identity in seed]
    for record in records:
        files.append(log, format_fault_line(record), mode=0o600, locked=True)
    record = records[target] if target >= 0 else FaultRecord(10000, "ccdan", "1", "lock-wait", "/w/team-mine/missing", 0)
    sent = []
    result = raise_repeated_fault(files, clock, log, "lock-wait", ORCHESTRATOR,
                                  lambda *args: sent.append(args), tool="ccdan", team="team-mine", record=record)
    assert result is expected
    assert [recipient for recipient, body in sent] == ([ORCHESTRATOR] if expected else [])
