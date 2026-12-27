# codechi:test zut
import json
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

import pytest

from moot_replies import search, timeline
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.model.moot_failure import MootFailure
from dan.runtime.doors.cmd_decide import cmd_decide
from dan.runtime.doors.cmd_milestone import cmd_milestone


OK = b'{"result":{"structuredContent":{"data":{}}}}'
FILED = b'{"result":{"structuredContent":{"data":{"fact_id":"99999999-9999-4999-8999-999999999999","subject":"lanes","predicate":"decided","object":"cut"}}}}'


@pytest.mark.parametrize("command, subject, predicate", [
    (cmd_decide, "lanes", "decided"),
    (cmd_milestone, "codeteam-jj", "milestone status codeteam-jj"),
], ids=["decide", "milestone"])
@pytest.mark.parametrize("outcome", ["confirmed", "missing", "unknown", "failure-text", "retire-failed",
                                     "retire-settled", "retire-unknown"])
def test_commands_file_outcome(command, subject, predicate, outcome, moot_script):
    old = {"fact_id": "1", "subject": subject, "predicate": predicate, "object": "old", "state": "active"}
    new = {"fact_id": "99999999-9999-4999-8999-999999999999", "subject": subject,
           "predicate": predicate, "object": "cut", "state": "active"}
    active = json.dumps({"result": {"structuredContent": {"data": {"facts": [old]}}}}).encode()
    both = json.dumps({"result": {"structuredContent": {"data": {"facts": [old, new]}}}}).encode()
    filed = FILED.replace(b'lanes', subject.encode()).replace(b'decided', predicate.encode())
    answers = [(active, 0)] + {
        "confirmed": [(filed, 0), (both, 0), (OK, 0)],
        "missing": [(OK, 61), (active, 0)],
        "unknown": [(filed, 0), (None, 0)],
        "failure-text": [(active, 0)],
        "retire-failed": [(filed, 0), (both, 0), (OK, 61), (timeline(old, completeness="complete"), 0),
                          (OK, 61), (timeline(old, completeness="complete"), 0)],
        "retire-settled": [(filed, 0), (both, 0), (OK, 61), (timeline({**old, "state": "withdrawn"}, completeness="complete"), 0)],
        "retire-unknown": [(filed, 0), (both, 0), (OK, 61), (timeline(new, completeness="complete"), 0)],
    }[outcome]
    home = Path("/memory")
    clock = FakeClock()
    files = FakeFiles(home / ".claude" / "plugins", clock=clock)
    files.write_text(home / ".claude" / "plugins" / "installed_plugins.json", '{"plugins":{"mootx01@x":{}}}')
    output = StringIO()
    errors = StringIO()
    net, call = moot_script(answers, clock)
    def call_with_failure(net, tool, arguments, *, timeout, caller=None):
        if tool == "moot_file_fact":
            return MootFailure("fact store is read-only", caller=caller, reply_keys=("id", "jsonrpc", "result"),
                               has_result=True, has_is_error=True)
        return call(net, tool, arguments, timeout=timeout, caller=caller)

    session = SimpleNamespace(ports=SimpleNamespace(files=files, clock=clock, stdout=lambda: output,
                                                    stderr=lambda: errors,
                                                    moot_call=call_with_failure if outcome == "failure-text" else call),
                              expand=lambda value: str(home), net=net)
    team = SimpleNamespace(product="codeteam-jj", home=Path("/team"))
    args = SimpleNamespace(subject=subject, list=False, read=False, text=["cut"])
    if outcome in ("confirmed", "retire-settled"):
        try:
            command(session, team, args)
        except SystemExit as exc:
            pytest.fail(f"confirmed write exited: {exc}")
        assert output.getvalue() == f"{'decided' if command is cmd_decide else 'milestone status'}: {subject}\n"
    else:
        with pytest.raises(SystemExit) as exc:
            command(session, team, args)
        expected = {
            (cmd_decide, "missing"): "ccdan decide: moot did not confirm the decision was filed: file: timed out (timeout); the outcome is unknown: read-back: fact not found",
            (cmd_decide, "unknown"): "ccdan decide: moot did not confirm the decision was filed: filed fact 99999999-9999-4999-8999-999999999999; the outcome is unknown: read-back: HTTP Error 404",
            (cmd_decide, "failure-text"): "ccdan decide: moot did not confirm the decision was filed: file: fact store is read-only",
            (cmd_milestone, "missing"): "ccdan milestone: moot did not confirm the milestone status was filed: file: timed out (timeout); the outcome is unknown: read-back: fact not found",
            (cmd_milestone, "unknown"): "ccdan milestone: moot did not confirm the milestone status was filed: filed fact 99999999-9999-4999-8999-999999999999; the outcome is unknown: read-back: HTTP Error 404",
            (cmd_milestone, "failure-text"): "ccdan milestone: moot did not confirm the milestone status was filed: file: fact store is read-only",
            (cmd_decide, "retire-failed"): "ccdan decide: filed, but older entries were not retired: retire: timed out (timeout); the outcome is unknown and fact 1 is still active; retried: retire: timed out (timeout); the outcome is unknown and fact 1 is still active",
            (cmd_milestone, "retire-failed"): "ccdan milestone: filed, but older entries were not retired: retire: timed out (timeout); the outcome is unknown and fact 1 is still active; retried: retire: timed out (timeout); the outcome is unknown and fact 1 is still active",
            (cmd_decide, "retire-unknown"): "ccdan decide: filed, but older entries were not retired: retire: timed out (timeout); the outcome is unknown: read-back: fact 1 not found",
            (cmd_milestone, "retire-unknown"): "ccdan milestone: filed, but older entries were not retired: retire: timed out (timeout); the outcome is unknown: read-back: fact 1 not found",
        }
        assert str(exc.value) == expected[command, outcome]
        assert output.getvalue() == ""
    assert errors.getvalue() == ({
        cmd_decide: "ccdan decide: filed; older entry retired per read-back: retire: timed out (timeout)\n",
        cmd_milestone: "ccdan milestone: filed; older entry retired per read-back: retire: timed out (timeout)\n",
    }[command] if outcome == "retire-settled" else "")
    tools = [json.loads(request[2])["params"]["name"] for request in net.requests]
    if outcome == "failure-text":
        assert tools == ["moot_fact_search", "moot_fact_search"]
    else:
        assert tools == {
            "confirmed": ["moot_fact_search", "moot_file_fact", "moot_fact_search", "moot_retire_fact"],
            "retire-failed": ["moot_fact_search", "moot_file_fact", "moot_fact_search", "moot_retire_fact", "moot_fact_timeline", "moot_retire_fact", "moot_fact_timeline"],
            "retire-settled": ["moot_fact_search", "moot_file_fact", "moot_fact_search", "moot_retire_fact", "moot_fact_timeline"],
            "retire-unknown": ["moot_fact_search", "moot_file_fact", "moot_fact_search", "moot_retire_fact", "moot_fact_timeline"],
            "missing": ["moot_fact_search", "moot_file_fact", "moot_fact_search"],
            "unknown": ["moot_fact_search", "moot_file_fact", "moot_fact_search"],
        }[outcome]


@pytest.mark.parametrize("response, expected_output, expected_error", [
    (json.dumps({"result": {"structuredContent": {"data": {"facts": [
        {"fact_id": "1", "subject": "codeteam-jj", "predicate": "milestone status codeteam-jj",
         "object": "M1 done", "state": "active", "event_time": "2026-12-17T00:00:00Z"}
    ]}}}}).encode(), "2026-12-17 milestone status codeteam-jj: M1 done\n", None),
    (b'{"result":{"structuredContent":{"data":{"facts":[]}}}}',
     "no milestone status filed for codeteam-jj\n", None),
    (json.dumps({"result": {"structuredContent": {"data": {"facts": [
        {"fact_id": str(i), "subject": "codeteam-jj", "predicate": "milestone status codeteam-jj", "state": "active"}
        for i in range(100)
    ]}}}}).encode(), "", "ccdan milestone: the milestone status was not read: search: full page; facts were not read in full"),
    (OK, "", "ccdan milestone: the milestone status was not read: search: no facts in reply"),
    (search({"fact_id": "1", "subject": "codeteam-jj", "predicate": "milestone status codeteam-jj",
             "object": "M1 done", "state": "active", "event_time": "2026-12-17T00:00:00Z"}),
     "2026-12-17 milestone status codeteam-jj: M1 done\n", None),
], ids=["found", "none", "fault", "no-facts", "live"])
def test_milestone_read(response, expected_output, expected_error, moot_script):
    home = Path("/memory")
    clock = FakeClock()
    files = FakeFiles(home / ".claude" / "plugins", clock=clock)
    files.write_text(home / ".claude" / "plugins" / "installed_plugins.json", '{"plugins":{"mootx01@x":{}}}')
    output = StringIO()
    net, call = moot_script(response, clock)
    session = SimpleNamespace(ports=SimpleNamespace(files=files, clock=clock, stdout=lambda: output, moot_call=call),
                              expand=lambda value: str(home), net=net)
    team = SimpleNamespace(product="codeteam-jj", home=Path("/team"))
    args = SimpleNamespace(read=True, text=[])
    if expected_error:
        with pytest.raises(SystemExit) as exc:
            cmd_milestone(session, team, args)
        assert str(exc.value) == expected_error
    else:
        cmd_milestone(session, team, args)
    assert output.getvalue() == expected_output
    assert len(net.requests) == 1
    assert json.loads(net.requests[0][2])["params"] == {
        "name": "moot_fact_search", "arguments": {"subject": "codeteam-jj", "predicate": "milestone status codeteam-jj",
                                                   "limit": 100}}


@pytest.mark.parametrize("response, expected_error", [
    (b'{"result":{"isError":true}}', "ccdan decide: the decisions were not read in full: search: tool error"),
    (OK, "ccdan decide: the decisions were not read in full: search: no facts in reply"),
], ids=["tool-error", "no-facts"])
def test_decide_list(response, expected_error, moot_script):
    home = Path("/memory")
    clock = FakeClock()
    files = FakeFiles(home / ".claude" / "plugins", clock=clock)
    files.write_text(home / ".claude" / "plugins" / "installed_plugins.json", '{"plugins":{"mootx01@x":{}}}')
    output = StringIO()
    net, call = moot_script(response, clock)
    session = SimpleNamespace(ports=SimpleNamespace(files=files, clock=clock, stdout=lambda: output, moot_call=call),
                              expand=lambda value: str(home), net=net)
    team = SimpleNamespace(product="codeteam-jj", home=Path("/team"))
    with pytest.raises(SystemExit) as exc:
        cmd_decide(session, team, SimpleNamespace(subject="lanes", list=True, text=[]))
    assert str(exc.value) == expected_error
    assert output.getvalue() == ""
    assert len(net.requests) == 1
    assert json.loads(net.requests[0][2])["params"] == {
        "name": "moot_fact_search", "arguments": {"subject": "lanes", "limit": 100}}
