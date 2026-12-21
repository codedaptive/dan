from collections.abc import Callable
from dataclasses import dataclass

from dan.ports.net import Net

from .decide_entry import DecideEntry

_DECISIONS = ("decided", "decision needed")


@dataclass
class MootDecideStore:
    net: Net
    team: str
    call: Callable[[Net, str, dict], dict | None]

    def _active_facts(self, subject: str) -> list[dict] | None:
        result = self.call(self.net, "moot_fact_search", {"subject": subject, "limit": 100})
        if result is None:
            return None
        return [fact for fact in result.get("data", {}).get("facts", []) if fact.get("state") == "active"]

    def file(self, entry: DecideEntry) -> bool:
        facts = self._active_facts(entry.subject)
        if facts is None:
            return False
        for fact in facts:
            if fact["subject"] != entry.subject:
                continue
            if fact["predicate"] not in (*_DECISIONS, f"milestone status {self.team}"):
                continue
            if self.call(self.net, "moot_retire_fact", {
                "fact_id": fact["fact_id"], "reason": "superseded",
            }) is None:
                return False
        predicate = entry.kind
        if predicate == "milestone status":
            predicate = f"milestone status {entry.team}"
        return self.call(self.net, "moot_file_fact", {
            "subject": entry.subject, "predicate": predicate, "object": entry.text,
        }) is not None

    def entries(self, subject: str) -> list[DecideEntry] | None:
        facts = self._active_facts(subject)
        if facts is None:
            return None
        return [
            DecideEntry(fact["event_time"][:10], fact["predicate"], self.team, fact["subject"], fact["object"])
            for fact in facts if fact["predicate"] in _DECISIONS
        ]
