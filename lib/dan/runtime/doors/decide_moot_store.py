from collections.abc import Callable
from dataclasses import dataclass, replace

from dan.model.moot_failure import MootFailure
from dan.ports.clock import Clock
from dan.ports.net import Net

from .active_facts import active_facts
from .decide_entry import DecideEntry
from .filed_outcome import filed_outcome
from .is_no_answer import is_no_answer
from .matching_id import matching_id
from .milestone_predicate import milestone_predicate
from .retire_outcome import RetireOutcome

_DECISIONS = ("decided", "decision needed")
_CEILING_S = 60
_FLOOR_S = 10
_FACTOR = 4
_PAGE = 100


@dataclass
class MootDecideStore:
    net: Net
    team: str
    call: Callable[..., object]
    clock: Clock

    def _ask(self, step: str, tool: str, arguments: dict, timeout: float) -> dict | MootFailure:
        result = self.call(self.net, tool, arguments, timeout=timeout, caller=step)
        if isinstance(result, dict):
            return result
        return replace(result, text=f"{step}: {result.text or 'no answer'}")

    def _active_facts(self, subject: str, predicate: str = "") -> list[dict] | MootFailure:
        query = {"subject": subject, "limit": _PAGE}
        if predicate.startswith("milestone status "):
            query["predicate"] = predicate
        result = self._ask("search", "moot_fact_search", query, _CEILING_S)
        return result if isinstance(result, MootFailure) else active_facts(result, "search", _PAGE)

    def file(self, entry: DecideEntry) -> object:
        predicate = milestone_predicate(entry.team) if entry.kind == "milestone status" else entry.kind
        family = _DECISIONS if predicate in _DECISIONS else (predicate,)
        start = self.clock.monotonic()
        facts = self._active_facts(entry.subject, predicate)
        elapsed = self.clock.monotonic() - start
        if isinstance(facts, MootFailure):
            return facts
        deadline = min(_CEILING_S, max(_FLOOR_S, _FACTOR * elapsed))
        old_ids = [
            fact_id for fact in facts
            if (fact_id := fact.get("fact_id")) and fact.get("subject") == entry.subject
            and fact.get("predicate") in family
        ]
        arguments = {"subject": entry.subject, "predicate": predicate, "object": entry.text}
        kept = self._file_and_confirm(arguments, facts, old_ids, deadline)
        if isinstance(kept, MootFailure):
            return kept
        predicates = {fact.get("fact_id"): fact.get("predicate") for fact in facts}
        return self._retire_all([fact_id for fact_id in old_ids if fact_id != kept], entry.subject, predicates, deadline)

    def _retire_all(
        self, fact_ids: list[str], subject: str, predicates: dict, deadline: float
    ) -> RetireOutcome | bool:
        settled = []
        for fact_id in fact_ids:
            outcome = self._retire(fact_id, subject, predicates[fact_id], deadline)
            if outcome is None:
                continue
            if not outcome.settled:
                return outcome
            settled.append(outcome.text)
        return RetireOutcome("; ".join(settled), settled=True) if settled else True

    def _retire(
        self, fact_id: str, subject: str, predicate: str, deadline: float, retry: bool = True
    ) -> RetireOutcome | None:
        answer = self._ask("retire", "moot_retire_fact", {"fact_id": fact_id, "reason": "superseded"}, deadline)
        if not isinstance(answer, MootFailure):
            return None
        failed = f"{answer.text} ({answer.kind})"
        reply = self._ask("read-back", "moot_fact_timeline", {"subject": subject, "predicate": predicate}, deadline)
        if isinstance(reply, MootFailure):
            return RetireOutcome(f"{failed}; the outcome is unknown: {reply.text}")
        outcome = RetireOutcome.from_timeline(failed, answer.kind, fact_id, reply)
        if not (retry and outcome.still_active and is_no_answer(answer)):
            return outcome
        again = self._retire(fact_id, subject, predicate, deadline, retry=False)
        if again is None or again.settled:
            return again
        return RetireOutcome(f"{outcome.text}; retried: {again.text}")

    def _file_and_confirm(
        self, arguments: dict, facts: list[dict], old_ids: list[str], deadline: float
    ) -> str | MootFailure:
        existing = matching_id(facts, arguments)
        if existing is not None:
            return existing
        answer = self._ask("file", "moot_file_fact", arguments, deadline)
        reply = self._ask("read-back", "moot_fact_search", {**arguments, "limit": _PAGE}, deadline)
        return filed_outcome(answer, reply, arguments, old_ids, _PAGE)

    def entries(self, subject: str) -> list[DecideEntry] | MootFailure:
        facts = self._active_facts(subject)
        if isinstance(facts, MootFailure):
            return facts
        return [
            DecideEntry((fact.get("event_time") or "")[:10], fact.get("predicate"), self.team,
                        fact.get("subject", ""), fact.get("object", ""))
            for fact in facts if fact.get("predicate") in _DECISIONS
        ]

    def milestone(self, product: str) -> DecideEntry | MootFailure | None:
        facts = self._active_facts(product, milestone_predicate(product))
        if isinstance(facts, MootFailure):
            return facts
        matches = [
            fact for fact in facts
            if fact.get("subject") == product and fact.get("predicate") == milestone_predicate(product)
        ]
        if not matches:
            return None
        newest = max(matches, key=lambda fact: fact.get("event_time") or "")
        return DecideEntry((newest.get("event_time") or "")[:10], "milestone status", self.team, product,
                           newest.get("object", ""))
