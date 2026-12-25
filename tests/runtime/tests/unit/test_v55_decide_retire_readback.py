# codechi:test zut
import json

import pytest

from moot_replies import BOTH, OK, RETIRE, SEARCH, timeline
from dan.model.errors import NetworkError
from dan.runtime.doors.decide_entry import DecideEntry
from dan.runtime.doors.decide_moot_store import MootDecideStore


@pytest.mark.parametrize("answer, readback, retry, expected, settled", [
    pytest.param(NetworkError("timed out", timeout=True), "withdrawn", None,
                 "retire: timed out (timeout)", True, id="retired-live"),
    pytest.param(NetworkError("timed out", timeout=True), "active-complete", "success",
                 None, False, id="timeout-retry-success"),
    pytest.param(NetworkError("timed out", timeout=True), "active", "success",
                 None, False, id="live-active-retry-success"),
    pytest.param(NetworkError("timed out", timeout=True), "active-complete", "failure",
                 "retire: timed out (timeout); the outcome is unknown and fact 1 is still active; retried: retire: no structuredContent (missing-data); fact 1 is still active",
                 False, id="timeout-retry-failure"),
    pytest.param(NetworkError("timed out", timeout=True), "active-complete", "settles",
                 "retire: no structuredContent (missing-data)", True, id="retry-settles"),
    pytest.param(NetworkError("timed out", timeout=True), "absent", None,
                 "retire: timed out (timeout); the outcome is unknown: read-back: fact 1 not found", False, id="absent"),
    pytest.param(NetworkError("timed out", timeout=True), "data-null", None,
                 "retire: timed out (timeout); the outcome is unknown: read-back: no facts in reply", False, id="data-null"),
    pytest.param(NetworkError("timed out", timeout=True), "no-facts", None,
                 "retire: timed out (timeout); the outcome is unknown: read-back: no facts in reply", False, id="no-facts"),
    pytest.param(NetworkError("timed out", timeout=True), "meta-null", None,
                 "retire: timed out (timeout); the outcome is unknown: read-back: meta is null", False, id="meta-null"),
    pytest.param(NetworkError("timed out", timeout=True), "no-meta", None,
                 "retire: timed out (timeout)", True, id="no-meta"),
    pytest.param(b'{"result":{"isError":true,"content":[{"text":"not available"}]}}', "active-complete", "success",
                 None, False, id="not-available-retry-success"),
    pytest.param(b'{"result":{}}', "active-complete", "success",
                 None, False, id="missing-data-retry-success"),
    pytest.param(NetworkError("Connection refused"), "active-complete", "success",
                 None, False, id="refused-retry-success"),
    pytest.param(NetworkError("HTTP Error 403", status=403), "active", None,
                 "retire: HTTP Error 403 (denied); fact 1 is still active", False, id="denied-still-active"),
])
def test_moot_file_retire_readback(answer, readback, retry, expected, settled, moot_script):
    old = {"fact_id": "1", "state": "active", "subject": "lanes", "predicate": "decided", "object": "old",
           "event_time": "2026-12-17T00:00:00Z"}
    new = {"fact_id": "2", "state": "active", "subject": "lanes", "predicate": "decided", "object": "cut",
           "event_time": "2026-12-18T00:00:00Z"}
    replies = {
        "withdrawn": timeline({**old, "state": "withdrawn"}, new),
        "active": timeline(old),
        "active-complete": timeline(old, completeness="complete"),
        "withdrawn-complete": timeline({**old, "state": "withdrawn"}, completeness="complete"),
        "absent": timeline(new),
        "data-null": b'{"result":{"structuredContent":{"data":null}}}',
        "no-facts": b'{"result":{"structuredContent":{"data":{}}}}',
        "meta-null": b'{"result":{"structuredContent":{"meta":null,"data":{"facts":[]}}}}',
        "no-meta": json.dumps({"result": {"structuredContent": {"data": {"facts": [{**old, "state": "withdrawn"}]}}}}).encode(),
    }
    timeline_call = ("moot_fact_timeline", {"subject": "lanes", "predicate": "decided"})
    answers = [(BOTH, 0), (answer, 0), (replies[readback], 0)]
    calls = [SEARCH, RETIRE, timeline_call]
    expected_callers = ["search", "retire", "read-back"]
    if retry:
        answers.append((OK if retry == "success" else b'{"result":{}}', 0))
        calls.append(RETIRE)
        expected_callers.append("retire")
        if retry != "success":
            answers.append((replies["withdrawn-complete" if retry == "settles" else "active-complete"], 0))
            calls.append(timeline_call)
            expected_callers.append("read-back")
    net, call = moot_script(answers)
    callers = []

    def recording_call(net, tool, arguments, *, timeout, caller=None):
        callers.append(caller)
        return call(net, tool, arguments, timeout=timeout, caller=caller)

    result = MootDecideStore(net, "codeteam-jj", recording_call, net.clock).file(
        DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"))
    if retry == "success":
        assert result is True
    else:
        assert (getattr(result, "text", None), getattr(result, "filed", False), getattr(result, "settled", False)) == (
            expected, True, settled)
    assert callers == expected_callers
    assert [json.loads(request[2])["params"] for request in net.requests] == [
        {"name": name, "arguments": args} for name, args in calls]
    assert [request[4] for request in net.requests] == [60] + [10] * (len(calls) - 1)
