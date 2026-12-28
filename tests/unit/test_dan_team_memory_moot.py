# codechi:test zut
import json
from copy import deepcopy

import pytest

from dan.adapters.team_memory_moot import MootTeamMemory
from dan.fakes.team_memory import FakeTeamMemory
from dan.model.decision import Decision
from dan.model.errors import NetworkError
from dan.model.handoff import Handoff
from dan.model.milestone_status import MilestoneStatus
from dan.model.question_record import QuestionRecord
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.net import Net


class MootStandIn(Net):
    def __init__(self, failure=None, malformed=None):
        self.failure = failure
        self.malformed = malformed if malformed is not None else {}
        self.calls = []
        self.facts = []
        self.memories = []
        self.requests = []
        self.tool_failures = {}
        self.timeline_answer = None

    def _request(self, method, url, body, timeout, headers):
        self.requests.append((method, url, headers))
        if self.failure == "network":
            raise NetworkError("moot offline")
        if self.failure == "error":
            return json.dumps({"result": {"isError": True, "content": [
                {"type": "text", "text": "moot refused"}]}}).encode()
        params = json.loads(body)["params"]
        tool, args = params["name"], params["arguments"]
        self.calls.append((tool, args.copy()))
        if tool in self.tool_failures:
            failure, remaining = self.tool_failures[tool]
            if remaining:
                self.tool_failures[tool] = (failure, remaining - 1)
                if failure == "timeout":
                    raise NetworkError("timed out")
                return json.dumps({"result": {"isError": True, "content": [
                    {"type": "text", "text": "moot refused"}]}}).encode()
        if tool == "moot_fact_timeline" and self.timeline_answer is not None:
            return json.dumps({"result": {"structuredContent": self.timeline_answer}}).encode()
        if tool == "moot_estate_status":
            data = {"estate_id": "estate-123", "state": "mounted"}
        elif tool == "moot_fact_timeline":
            data = {"facts": [f.copy() for f in self.facts if f["subject"] == args["subject"]]}
        elif tool == "moot_fact_search":
            data = {"facts": sorted((f.copy() for f in self.facts
                                     if f["state"] == "active" and args.get("query", "") in f["subject"]
                                     and args.get("subject", f["subject"]) == f["subject"]),
                                    key=lambda f: f["event_time"])}
        elif tool == "moot_file_fact":
            fact = {k: args[k] for k in ("subject", "predicate", "object", "event_time")}
            fact.update(fact_id=f"f{len(self.facts) + 1}", state="active")
            self.facts.append(fact)
            data = fact.copy()
        elif tool == "moot_retire_fact":
            fact = next(f for f in self.facts if f["fact_id"] == args["fact_id"])
            fact.update(state="withdrawn", reason=args["reason"])
            data = {"fact_id": fact["fact_id"]}
        elif tool == "moot_file_memory":
            memory = {k: args[k] for k in ("subject", "location", "content", "event_time")}
            memory["memory_id"] = f"m{len(self.memories) + 1}"
            memory["filed_at"] = f"2026-01-01T00:00:{len(self.memories):02d}Z"
            self.memories.append(memory)
            data = {"memory_id": memory["memory_id"], "placement": {"wing": "w", "room": "r"}, "fetch": {}}
        elif tool == "moot_memory_search":
            data = {"results": [{"memory_id": m["memory_id"], "subject": m["subject"],
                                 "fetch": {"tool": "moot_memory_get", "arguments": {"memory_ids": [m["memory_id"]]}}}
                                for m in self.memories]}
        elif tool == "moot_memory_get":
            data = {"memories": [m.copy() for m in self.memories if m["memory_id"] in args["memory_ids"]]}
        else:
            raise AssertionError(tool)
        if tool in self.malformed:
            data = self.malformed[tool](data)
        return json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"structuredContent": {"data": data}}}).encode()


def test_questions():
    net = MootStandIn()
    questions = FakeTeamMemory(stray_lines=["- not a question"])
    memory = MootTeamMemory(net, "dan-2x", "dan", questions)
    question = QuestionRecord("q1", "2026-01-01", "A", "First?")
    memory.ask(question)
    assert questions.open_questions() == [question]
    assert memory.open_questions() == [question]
    assert memory.used("q1") is True
    assert memory.used("missing") is False
    assert memory.stray_lines() == ["- not a question"]
    memory.close("q1", "answered", "Done", "2026-01-05", "D")
    assert questions.open_questions() == []
    assert memory.used("q1") is True
    assert net.calls == []


@pytest.mark.parametrize(("words", "replaced", "expected"), [
    ("", False, [Decision("Build Queue", "2026-01-03", "D", "Tie"),
                 Decision("Release Plan", "2026-01-03", "C", "New"),
                 Decision("Other", "2026-01-02", "B", "Untouched")]),
    ("", True, [Decision("Build Queue", "2026-01-03", "D", "Tie"),
                Decision("Release Plan", "2026-01-03", "C", "New"),
                Decision("Other", "2026-01-02", "B", "Untouched"),
                Decision("Release Plan", "2026-01-01", "A", "Old", "2026-01-03")]),
    ("Release Build", False, []),
    ("pLa ReLe", False, [Decision("Release Plan", "2026-01-03", "C", "New")]),
    ("pLa ReLe", True, [Decision("Release Plan", "2026-01-03", "C", "New"),
                        Decision("Release Plan", "2026-01-01", "A", "Old", "2026-01-03")]),
])
def test_decisions(words, replaced, expected):
    net = MootStandIn()
    memory = MootTeamMemory(net, "dan-2x", "dan", FakeTeamMemory())
    memory.decide(Decision("Release Plan", "2026-01-01", "A", "Old"))
    memory.decide(Decision("Other", "2026-01-02", "B", "Untouched"))
    memory.decide(Decision("Release Plan", "2026-01-03", "C", "New"))
    memory.decide(Decision("Build Queue", "2026-01-03", "D", "Tie"))
    assert memory.decisions(words, replaced) == expected
    assert net.facts[0]["subject"] == "decision dan-2x Release Plan"
    assert net.facts[0]["state"] == "withdrawn"
    assert net.facts[2]["fact_id"] in net.facts[0]["reason"]
    assert ("moot_file_fact", {"subject": "decision dan-2x Release Plan", "predicate": "by A",
                               "object": "Old", "event_time": "2026-01-01T00:00:00Z",
                               "estate_id": "estate-123"}) in net.calls
    assert ("moot_fact_search", {"query": "decision dan-2x", "limit": 500,
                                 "estate_id": "estate-123"}) in net.calls
    assert all(request == ("POST", "http://127.0.0.1:4242", {
        "Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
               for request in net.requests)


@pytest.mark.parametrize(("stamp", "other", "next_stamp"), [
    pytest.param("2025-12-01T10:00:00Z", None, "2025-12-01T10:00:01Z", id="full-utc"),
    pytest.param("2025-12-01T09:00:00Z", "2025-12-01T10:00:00Z", "2025-12-01T10:00:01Z", id="latest-same-day"),
    pytest.param("2025-12-01", None, None, id="bare-date-refused"),
])
def test_decisions_interim(stamp, other, next_stamp):
    net = MootStandIn()
    net.facts.append({"fact_id": "f1", "subject": "decision dan-2x Old Rule", "predicate": "is",
                      "object": "Kept", "event_time": stamp, "state": "active"})
    if other is not None:
        net.facts.append({"fact_id": "f2", "subject": "decision dan-2x Other Rule", "predicate": "is",
                          "object": "Also", "event_time": other, "state": "active"})
    memory = MootTeamMemory(net, "dan-2x", "dan", FakeTeamMemory())
    assert Decision("Old Rule", "2025-12-01", "", "Kept") in memory.decisions()
    if next_stamp is None:
        before = deepcopy(net.facts)
        with pytest.raises(TeamMemoryError, match="decision dan-2x Old Rule"):
            memory.decide(Decision("Old Rule", "2025-12-01", "B", "New"))
        assert not any(tool in {"moot_file_fact", "moot_retire_fact"} for tool, _ in net.calls)
        assert net.facts == before
        return
    memory.decide(Decision("Old Rule", "2025-12-01", "B", "New"))
    assert net.facts[-1]["event_time"] == next_stamp


@pytest.mark.parametrize("bare_date", [
    pytest.param(False, id="normal"),
    pytest.param(True, id="bare-date-refused"),
])
def test_milestone_status(bare_date):
    net = MootStandIn()
    memory = MootTeamMemory(net, "dan-2x", "dan", FakeTeamMemory())
    if bare_date:
        net.facts.append({"fact_id": "f1", "subject": "dan-2x", "predicate": "milestone status dan-2x",
                          "object": "Started", "event_time": "2026-01-01", "state": "active"})
        before = deepcopy(net.facts)
        with pytest.raises(TeamMemoryError, match=r"'dan-2x'"):
            memory.set_milestone_status(MilestoneStatus("2026-01-01", "B", "Finished"))
        assert not any(tool in {"moot_file_fact", "moot_retire_fact"} for tool, _ in net.calls)
        assert net.facts == before
        return
    assert memory.milestone_status() is None
    memory.set_milestone_status(MilestoneStatus("2026-01-01", "A", "Started"))
    assert ("moot_file_fact", {"subject": "dan-2x", "predicate": "milestone status dan-2x",
                               "object": "Started", "event_time": "2026-01-01T00:00:00Z",
                               "estate_id": "estate-123"}) in net.calls
    memory.set_milestone_status(MilestoneStatus("2026-01-02", "B", "Finished"))
    assert memory.milestone_status() == MilestoneStatus("2026-01-02", "", "Finished")
    assert net.facts[0]["state"] == "withdrawn"
    retire, = (args for tool, args in net.calls if tool == "moot_retire_fact")
    assert retire["fact_id"] == net.facts[0]["fact_id"]
    assert net.facts[1]["fact_id"] in retire["reason"]
    assert "by A" not in json.dumps(net.calls) and "by B" not in json.dumps(net.calls)


def test_milestone_status_other_predicate():
    net = MootStandIn()
    net.facts.append({"fact_id": "f1", "subject": "dan-2x", "predicate": "is", "object": "Other",
                      "event_time": "2026-01-01T00:00:00Z", "state": "active"})
    memory = MootTeamMemory(net, "dan-2x", "dan", FakeTeamMemory())
    assert memory.milestone_status() is None
    memory.set_milestone_status(MilestoneStatus("2026-01-02", "B", "Finished"))
    assert net.facts[0]["state"] == "active"
    assert memory.milestone_status() == MilestoneStatus("2026-01-02", "", "Finished")


def test_handoff():
    net = MootStandIn()
    memory = MootTeamMemory(net, "dan-2x", "dan", FakeTeamMemory())
    assert memory.handoff("missing") is None
    memory.write_handoff(Handoff("A", "2026-01-05T10:20:30Z", "First"))
    memory.write_handoff(Handoff("B", "2026-01-02T00:00:00Z", "Other"))
    assert net.memories[0]["event_time"] == "2026-01-05T10:20:30Z"
    assert net.memories[1]["event_time"] == "2026-01-02T00:00:00Z"
    assert memory.handoff("A") == Handoff("A", "2026-01-01T00:00:00Z", "First")
    assert memory.handoff("B") == Handoff("B", "2026-01-01T00:00:01Z", "Other")
    memory.write_handoff(Handoff("A", "2026-01-03T00:00:00Z", "Replacement"))
    assert memory.handoff("A") == Handoff("A", "2026-01-01T00:00:02Z", "Replacement")
    assert memory.handoff("B") == Handoff("B", "2026-01-01T00:00:01Z", "Other")
    memory.write_handoff(Handoff("A", "2025-12-31T00:00:00Z", "Filed later but older"))
    assert memory.handoff("A") == Handoff("A", "2026-01-01T00:00:03Z", "Filed later but older")
    memory.write_handoff(Handoff("A", "2026-01-03T00:00:00Z", "Later filing"))
    assert memory.handoff("A") == Handoff("A", "2026-01-01T00:00:04Z", "Later filing")
    assert net.memories[0]["location"] == "seat/dan/A/handoff"
    assert ("moot_memory_search", {"query": "seat/dan/A/handoff", "limit": 100,
                                   "estate_id": "estate-123"}) in net.calls


@pytest.mark.parametrize(("method", "args"), [
    ("decide", (Decision("Release Plan", "2026-01-01", "A", "Old"),)),
    ("decisions", ()),
    ("set_milestone_status", (MilestoneStatus("2026-01-01", "A", "Started"),)),
    ("milestone_status", ()),
    ("write_handoff", (Handoff("A", "2026-01-01T00:00:00Z", "First"),)),
    ("handoff", ("A",)),
])
@pytest.mark.parametrize(("failure", "reason"), [("network", "moot offline"), ("error", "moot refused")])
def test_moot_failure(method, args, failure, reason):
    memory = MootTeamMemory(MootStandIn(failure), "dan-2x", "dan", FakeTeamMemory())
    with pytest.raises(TeamMemoryError, match=reason):
        getattr(memory, method)(*args)


@pytest.mark.parametrize(("method", "tool", "key", "field", "value"), [
    pytest.param("handoff", "moot_memory_search", "results", None, None, id="handoff-results-missing"),
    pytest.param("handoff", "moot_memory_search", "results", None, 42, id="handoff-results-not-list"),
    pytest.param("handoff", "moot_memory_search", "results", "item", 42, id="handoff-result-not-dict"),
    pytest.param("handoff", "moot_memory_search", "results", "subject", 42, id="handoff-subject-not-string"),
    pytest.param("handoff", "moot_memory_get", "memories", None, None, id="handoff-memories-missing"),
    pytest.param("handoff", "moot_memory_get", "memories", "filed_at", 42, id="handoff-filed-at-not-string"),
    pytest.param("handoff", "moot_memory_get", "memories", "filed_at", "2026-13-01T00:00:00Z",
                 id="handoff-filed-at-unreadable"),
    pytest.param("handoff", "moot_memory_get", "memories", "event_time", "2026-01", id="handoff-event-time-short"),
    pytest.param("decisions", "moot_fact_search", "facts", None, None, id="decisions-facts-missing"),
    pytest.param("decisions", "moot_fact_search", "facts", "item", 42, id="decisions-fact-not-dict"),
    pytest.param("decisions", "moot_fact_search", "facts", "subject", 42, id="decisions-subject-not-string"),
    pytest.param("decisions", "moot_fact_search", "facts", "event_time", "", id="decisions-event-time-empty"),
    pytest.param("replaced", "moot_fact_timeline", "facts", None, 42, id="decisions-timeline-facts-not-list"),
    pytest.param("milestone_status", "moot_fact_search", "facts", "state", 42, id="milestone-state-not-string"),
    pytest.param("milestone_status", "moot_fact_search", "facts", "event_time", "2026-01", id="milestone-event-time-short"),
    pytest.param("decide", "moot_file_fact", None, "fact_id", None, id="decide-file-fact-id-missing"),
    pytest.param("set_milestone_status", "moot_file_fact", None, "fact_id", 42, id="set-milestone-file-fact-id-not-string"),
])
def test_malformed_moot_reply(method, tool, key, field, value):
    net = MootStandIn()
    memory = MootTeamMemory(net, "dan-2x", "dan", FakeTeamMemory())
    memory.write_handoff(Handoff("A", "2026-01-01T00:00:00Z", "First"))
    memory.decide(Decision("Plan", "2026-01-01", "A", "Old"))
    memory.set_milestone_status(MilestoneStatus("2026-01-01", "A", "Started"))

    def malformed(data):
        if field is None:
            if value is None:
                del data[key]
            else:
                data[key] = value
        elif field == "item":
            data[key][0] = value
        else:
            item = data[key][0] if key is not None else data
            if value is None:
                del item[field]
            else:
                item[field] = value
        return data

    net.malformed[tool] = malformed
    calls = {
        "handoff": lambda: memory.handoff("A"),
        "decisions": lambda: memory.decisions(),
        "replaced": lambda: memory.decisions(replaced=True),
        "milestone_status": lambda: memory.milestone_status(),
        "decide": lambda: memory.decide(Decision("Plan", "2026-01-02", "B", "New")),
        "set_milestone_status": lambda: memory.set_milestone_status(MilestoneStatus("2026-01-02", "B", "Done")),
    }
    what = key if field is None or field == "item" else field
    with pytest.raises(TeamMemoryError, match=f"{tool}: .*{what}"):
        calls[method]()


@pytest.mark.parametrize(("failure", "timeline", "expected", "retire_count", "timeline_count"), [
    pytest.param(None, None, None, 1, 0, id="retire-succeeds"),
    pytest.param("error", "withdrawn", "settled", 1, 1, id="refused-withdrawn"),
    pytest.param("error", "retired", "settled", 1, 1, id="refused-retired"),
    pytest.param("error", "active", "still active", 1, 1, id="refused-active"),
    pytest.param("timeout", "active", "settled", 2, 1, id="timeout-active-retry"),
    pytest.param("timeout", "withdrawn", "settled", 1, 1, id="timeout-withdrawn"),
    pytest.param("error", "missing", "unknown", 1, 1, id="fact-missing"),
    pytest.param("error", "superseded", "unknown", 1, 1, id="other-state"),
    pytest.param("error", "no-facts", "unknown", 1, 1, id="facts-missing"),
    pytest.param("error", "null-facts", "unknown", 1, 1, id="facts-null"),
    pytest.param("error", "null-meta", "unknown", 1, 1, id="meta-null"),
    pytest.param("error", "incomplete", "settled", 1, 1, id="meta-incomplete"),
    pytest.param("error", "timeline-timeout", "unknown", 1, 1, id="timeline-timeout"),
    pytest.param("error", "timeline-error", "unknown", 1, 1, id="timeline-error"),
    pytest.param("error", "multiple-mixed", "still active", 2, 1, id="multiple-old-one-fails"),
    pytest.param("error", "multiple-fail", "still active", 2, 2, id="multiple-old-both-fail"),
])
def test_decide_retire_outcome(failure, timeline, expected, retire_count, timeline_count):
    net = MootStandIn()
    memory = MootTeamMemory(net, "dan-2x", "dan", FakeTeamMemory())
    assert memory.decide(Decision("Release Plan", "2026-01-01", "A", "Old")) == []
    old = net.facts[0].copy()
    if timeline in {"multiple-mixed", "multiple-fail"}:
        net.facts.append(dict(old, fact_id="f2"))
    if failure:
        net.tool_failures["moot_retire_fact"] = (failure, 2 if timeline == "multiple-fail" else 1)
    if timeline in {"timeline-timeout", "timeline-error"}:
        net.tool_failures["moot_fact_timeline"] = (timeline.removeprefix("timeline-"), 1)
    elif timeline:
        state = "withdrawn" if timeline in {"null-meta", "incomplete"} else timeline
        if timeline in {"multiple-mixed", "multiple-fail"}:
            state = "active"
        old["state"] = state
        data = {"facts": [old]}
        if timeline in {"multiple-mixed", "multiple-fail"}:
            data["facts"].append(dict(old, fact_id="f2"))
        if timeline == "missing":
            data = {"facts": [dict(old, fact_id="other", state="withdrawn")]}
        elif timeline == "no-facts":
            data = {}
        elif timeline == "null-facts":
            data = {"facts": None}
        net.timeline_answer = {"data": data}
        if timeline == "null-meta":
            net.timeline_answer["meta"] = None
        elif timeline == "incomplete":
            net.timeline_answer["meta"] = {"completeness": "incomplete"}
    result = memory.decide(Decision("Release Plan", "2026-01-02", "B", "New"))
    if expected is None:
        assert result == []
    else:
        expected_ids = ["f1", "f2"] if timeline == "multiple-fail" else ["f1"]
        assert sorted((outcome.fact_id, outcome.state) for outcome in result) == [
            (fact_id, expected) for fact_id in expected_ids]
        assert all(isinstance(outcome.reason, str) and outcome.reason for outcome in result)
    calls = net.calls
    assert sum(tool == "moot_retire_fact" for tool, _ in calls) == retire_count
    assert sum(tool == "moot_fact_timeline" for tool, _ in calls) == timeline_count
    retired_ids = [args["fact_id"] for tool, args in calls if tool == "moot_retire_fact"]
    if timeline in {"multiple-mixed", "multiple-fail"}:
        assert sorted(retired_ids) == ["f1", "f2"]
    else:
        assert retired_ids == ["f1"] * retire_count
    assert all(args["subject"] == "decision dan-2x Release Plan"
               for tool, args in calls if tool == "moot_fact_timeline")
    assert [tool for tool, _ in calls].count("moot_file_fact") == 2
    assert [tool for tool, _ in calls].index("moot_retire_fact") > max(
        i for i, (tool, _) in enumerate(calls) if tool == "moot_file_fact")


@pytest.mark.parametrize("tool", [
    pytest.param("moot_fact_search", id="search"),
    pytest.param("moot_file_fact", id="file"),
])
@pytest.mark.parametrize("failure", ["timeout", "error"])
def test_decide_before_filing_failure(tool, failure):
    net = MootStandIn()
    memory = MootTeamMemory(net, "dan-2x", "dan", FakeTeamMemory())
    assert memory.decide(Decision("Release Plan", "2026-01-01", "A", "Old")) == []
    start = len(net.calls)
    net.tool_failures[tool] = (failure, 1)
    with pytest.raises(TeamMemoryError):
        memory.decide(Decision("Release Plan", "2026-01-02", "B", "New"))
    assert not any(name == "moot_retire_fact" for name, _ in net.calls[start:])
    assert net.facts[0]["fact_id"] == "f1"
    assert net.facts[0]["state"] == "active"


def test_set_milestone_status_retire_outcome():
    net = MootStandIn()
    memory = MootTeamMemory(net, "dan-2x", "dan", FakeTeamMemory())
    assert memory.set_milestone_status(MilestoneStatus("2026-01-01", "A", "Started")) == []
    net.tool_failures["moot_retire_fact"] = ("error", 1)
    net.timeline_answer = {"data": {"facts": [dict(net.facts[0], state="active")]}}
    result = memory.set_milestone_status(MilestoneStatus("2026-01-02", "B", "Finished"))
    assert len(result) == 1
    assert (result[0].state, result[0].fact_id) == ("still active", "f1")
    assert isinstance(result[0].reason, str) and result[0].reason
    assert [name for name, _ in net.calls].count("moot_retire_fact") == 1
    assert [name for name, _ in net.calls].count("moot_fact_timeline") == 1
    assert next(args["subject"] for name, args in net.calls if name == "moot_fact_timeline") == "dan-2x"
    assert next(args["fact_id"] for name, args in net.calls if name == "moot_retire_fact") == "f1"


def test_estate_id():
    net = MootStandIn()
    memory = MootTeamMemory(net, "dan-2x", "dan", FakeTeamMemory())
    memory.decide(Decision("Release Plan", "2026-01-01", "A", "Old"))
    memory.decide(Decision("Release Plan", "2026-01-03", "C", "New"))
    memory.decisions(replaced=True)
    memory.set_milestone_status(MilestoneStatus("2026-01-01", "A", "Started"))
    memory.milestone_status()
    memory.write_handoff(Handoff("A", "2026-01-01T00:00:00Z", "First"))
    memory.handoff("A")
    assert net.calls[0] == ("moot_estate_status", {})
    assert sum(tool == "moot_estate_status" for tool, _ in net.calls) == 1
    assert all(args["estate_id"] == "estate-123" for _, args in net.calls[1:])
