from collections.abc import Callable
from dataclasses import dataclass

from dan.ports.net import Net

from .decide_entry import DecideEntry

_DECISIONS = ("decided", "decision needed")
_PAGE = 100


@dataclass(frozen=True)
class _Failure:
    text: str
    filed: bool = False


def _matching_id(facts: list[dict], arguments: dict, skip: list[str] | tuple[str, ...] = ()) -> str | None:
    for fact in facts:
        fact_id = fact.get("fact_id")
        if fact_id and fact_id not in skip and all(fact.get(k) == v for k, v in arguments.items()):
            return fact_id
    return None


@dataclass
class MootDecideStore:
    net: Net
    team: str
    call: Callable[[Net, str, dict], object]

    def _ask(self, step: str, tool: str, arguments: dict) -> dict | _Failure:
        result = self.call(self.net, tool, arguments)
        if isinstance(result, dict):
            return result
        return _Failure(f"{step}: {getattr(result, 'text', None) or 'no answer'}")

    def _active_facts(self, subject: str, step: str) -> list[dict] | _Failure:
        result = self._ask(step, "moot_fact_search", {"subject": subject, "limit": _PAGE})
        if isinstance(result, _Failure):
            return result
        facts = result.get("data", {}).get("facts", [])
        if len(facts) >= _PAGE:
            return _Failure(f"{step}: full page; facts were not read in full")
        return [fact for fact in facts if fact.get("state") == "active"]

    def file(self, entry: DecideEntry) -> object:
        predicate = f"milestone status {entry.team}" if entry.kind == "milestone status" else entry.kind
        family = _DECISIONS if predicate in _DECISIONS else (predicate,)
        facts = self._active_facts(entry.subject, "search")
        if isinstance(facts, _Failure):
            return facts
        old_ids = [
            fact_id for fact in facts
            if (fact_id := fact.get("fact_id")) and fact.get("subject") == entry.subject
            and fact.get("predicate") in family
        ]
        arguments = {"subject": entry.subject, "predicate": predicate, "object": entry.text}
        new_id = _matching_id(facts, arguments) or self._file_and_confirm(arguments, old_ids)
        if isinstance(new_id, _Failure):
            return new_id
        for fact_id in old_ids:
            if fact_id == new_id:
                continue
            answer = self._ask("retire", "moot_retire_fact", {"fact_id": fact_id, "reason": "superseded"})
            if isinstance(answer, _Failure):
                return _Failure(answer.text, filed=True)
        return True

    def _file_and_confirm(self, arguments: dict, old_ids: list[str]) -> str | _Failure:
        answer = self._ask("file", "moot_file_fact", arguments)
        active = self._active_facts(arguments["subject"], "read-back")
        if isinstance(active, _Failure):
            return active
        if isinstance(answer, _Failure):
            return _matching_id(active, arguments, old_ids) or answer
        new_id = answer.get("data", {}).get("fact_id")
        if new_id and any(fact.get("fact_id") == new_id for fact in active):
            return new_id
        return _Failure(f"read-back: filed fact {new_id} is not active")

    def entries(self, subject: str) -> list[DecideEntry] | None:
        facts = self._active_facts(subject, "search")
        if isinstance(facts, _Failure):
            return None
        return [
            DecideEntry(fact["event_time"][:10], fact["predicate"], self.team, fact["subject"], fact["object"])
            for fact in facts if fact["predicate"] in _DECISIONS
        ]
