# codechi:test zut
import json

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
    def __init__(self, failure=None):
        self.failure = failure
        self.calls = []
        self.facts = []
        self.memories = []
        self.requests = []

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


def test_decisions_interim():
    net = MootStandIn()
    net.facts.append({"fact_id": "f1", "subject": "decision dan-2x Old Rule", "predicate": "is",
                      "object": "Kept", "event_time": "2025-12-01T10:00:00Z", "state": "active"})
    memory = MootTeamMemory(net, "dan-2x", "dan", FakeTeamMemory())
    assert memory.decisions() == [Decision("Old Rule", "2025-12-01", "", "Kept")]


def test_milestone_status():
    net = MootStandIn()
    memory = MootTeamMemory(net, "dan-2x", "dan", FakeTeamMemory())
    assert memory.milestone_status() is None
    memory.set_milestone_status(MilestoneStatus("2026-01-01", "A", "Started"))
    assert memory.milestone_status() == MilestoneStatus("2026-01-01", "A", "Started")
    memory.set_milestone_status(MilestoneStatus("2026-01-02", "B", "Finished"))
    assert memory.milestone_status() == MilestoneStatus("2026-01-02", "B", "Finished")
    assert net.facts[0]["subject"] == "milestone status dan-2x"
    assert net.facts[0]["state"] == "withdrawn"
    assert net.facts[1]["fact_id"] in net.facts[0]["reason"]


def test_handoff():
    net = MootStandIn()
    memory = MootTeamMemory(net, "dan-2x", "dan", FakeTeamMemory())
    assert memory.handoff("missing") is None
    memory.write_handoff(Handoff("A", "2026-01-01", "First"))
    memory.write_handoff(Handoff("B", "2026-01-02", "Other"))
    assert memory.handoff("A") == Handoff("A", "2026-01-01", "First")
    assert memory.handoff("B") == Handoff("B", "2026-01-02", "Other")
    memory.write_handoff(Handoff("A", "2026-01-03", "Replacement"))
    assert memory.handoff("A") == Handoff("A", "2026-01-03", "Replacement")
    assert memory.handoff("B") == Handoff("B", "2026-01-02", "Other")
    memory.write_handoff(Handoff("A", "2025-12-31", "Filed later but older"))
    assert memory.handoff("A") == Handoff("A", "2025-12-31", "Filed later but older")
    memory.write_handoff(Handoff("A", "2026-01-03", "Later filing"))
    assert memory.handoff("A") == Handoff("A", "2026-01-03", "Later filing")
    assert net.memories[0]["location"] == "seat/dan/A/handoff"
    assert ("moot_memory_search", {"query": "seat/dan/A/handoff", "limit": 100,
                                   "estate_id": "estate-123"}) in net.calls


@pytest.mark.parametrize(("method", "args"), [
    ("decide", (Decision("Release Plan", "2026-01-01", "A", "Old"),)),
    ("decisions", ()),
    ("set_milestone_status", (MilestoneStatus("2026-01-01", "A", "Started"),)),
    ("milestone_status", ()),
    ("write_handoff", (Handoff("A", "2026-01-01", "First"),)),
    ("handoff", ("A",)),
])
@pytest.mark.parametrize(("failure", "reason"), [("network", "moot offline"), ("error", "moot refused")])
def test_moot_failure(method, args, failure, reason):
    memory = MootTeamMemory(MootStandIn(failure), "dan-2x", "dan", FakeTeamMemory())
    with pytest.raises(TeamMemoryError, match=reason):
        getattr(memory, method)(*args)


def test_estate_id():
    net = MootStandIn()
    memory = MootTeamMemory(net, "dan-2x", "dan", FakeTeamMemory())
    memory.decide(Decision("Release Plan", "2026-01-01", "A", "Old"))
    memory.decide(Decision("Release Plan", "2026-01-03", "C", "New"))
    memory.decisions(replaced=True)
    memory.set_milestone_status(MilestoneStatus("2026-01-01", "A", "Started"))
    memory.milestone_status()
    memory.write_handoff(Handoff("A", "2026-01-01", "First"))
    memory.handoff("A")
    assert net.calls[0] == ("moot_estate_status", {})
    assert sum(tool == "moot_estate_status" for tool, _ in net.calls) == 1
    assert all(args["estate_id"] == "estate-123" for _, args in net.calls[1:])
