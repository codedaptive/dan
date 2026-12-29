import json
from datetime import datetime, timedelta, timezone

from dan.model.errors import NetworkError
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
            if "kind" in args:
                memory["kind"] = args["kind"]
            memory["memory_id"] = f"m{len(self.memories) + 1}"
            filed = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=len(self.memories))
            memory["filed_at"] = filed.strftime("%Y-%m-%dT%H:%M:%SZ")
            self.memories.append(memory)
            data = {"memory_id": memory["memory_id"], "placement": {"wing": "w", "room": "r"}, "fetch": {}}
        elif tool == "moot_memory_search":
            assert 1 <= args["limit"] <= 500
            assert set(args) <= {"query", "limit", "estate_id"}
            matches = [m for m in self.memories if args["query"] in m["subject"]]
            data = {"results": [{"memory_id": m["memory_id"], "subject": m["subject"],
                                 "fetch": {"tool": "moot_memory_get", "arguments": {"memory_ids": [m["memory_id"]]}}}
                                for m in matches[:args["limit"]]]}
        elif tool == "moot_memory_get":
            assert len(args["memory_ids"]) <= 50
            data = {"memories": [m.copy() for m in self.memories if m["memory_id"] in args["memory_ids"]]}
        else:
            raise AssertionError(tool)
        if tool in self.malformed:
            data = self.malformed[tool](data)
        return json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"structuredContent": {"data": data}}}).encode()


