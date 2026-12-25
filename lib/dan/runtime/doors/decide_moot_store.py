from collections.abc import Callable
from dataclasses import dataclass, replace

from dan.model.moot_failure import MootFailure
from dan.ports.clock import Clock
from dan.ports.net import Net

from .active_facts import active_facts
from .decide_entry import DecideEntry
from .milestone_predicate import milestone_predicate
from .no_answer import is_no_answer
from .retire_outcome import RetireOutcome

_DECISIONS = ("decided", "decision needed")
_CEILING_S = 60
_FLOOR_S = 10
_FACTOR = 4
_PAGE = 100


def _matching_id(facts: list[dict], arguments: dict, old_ids: list[str] | None = None) -> str | MootFailure | None:
    for fact in facts:
        fact_id = fact.get("fact_id")
        if old_ids is not None and (not fact_id or fact_id in old_ids):
            continue
        if all(fact.get(k) == v for k, v in arguments.items()):
            return fact_id or MootFailure("search: matching fact has no id")
    return None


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

    def _active_facts(self, subject: str, step: str, timeout: float) -> list[dict] | MootFailure:
        result = self._ask(step, "moot_fact_search", {"subject": subject, "limit": _PAGE}, timeout)
        return result if isinstance(result, MootFailure) else active_facts(result, step, _PAGE)

    def file(self, entry: DecideEntry) -> object:
        predicate = milestone_predicate(entry.team) if entry.kind == "milestone status" else entry.kind
        family = _DECISIONS if predicate in _DECISIONS else (predicate,)
        start = self.clock.monotonic()
        facts = self._active_facts(entry.subject, "search", _CEILING_S)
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

    def _retire_all(self, fact_ids: list[str], subject: str, predicates: dict, deadline: float) -> RetireOutcome | bool:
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
        if again is None:
            return None
        return RetireOutcome(f"{outcome.text}; retried: {again.text}", settled=again.settled)

    def _file_and_confirm(
        self, arguments: dict, facts: list[dict], old_ids: list[str], deadline: float, retry: bool = True
    ) -> str | MootFailure:
        existing = _matching_id(facts, arguments)
        if existing is not None:
            return existing
        answer = self._ask("file", "moot_file_fact", arguments, deadline)
        active = self._active_facts(arguments["subject"], "read-back", deadline)
        if isinstance(answer, MootFailure):
            return self._settle_failed_file(answer, active, arguments, old_ids, deadline, retry)
        if isinstance(active, MootFailure):
            return active
        new_id = answer.get("data", {}).get("fact_id")
        if new_id and any(fact.get("fact_id") == new_id for fact in active):
            return new_id
        return MootFailure(f"read-back: filed fact {new_id} is not active")

    def _settle_failed_file(
        self, answer: MootFailure, active: list[dict] | MootFailure, arguments: dict, old_ids: list[str],
        deadline: float, retry: bool
    ) -> str | MootFailure:
        failed = f"{answer.text} ({answer.kind})"
        if isinstance(active, MootFailure):
            return replace(active, text=f"{failed}; the outcome is unknown: {active.text}")
        landed = _matching_id(active, arguments, old_ids)
        if landed or not (retry and is_no_answer(answer)):
            return landed or answer
        again = self._file_and_confirm(arguments, active, old_ids, deadline, retry=False)
        return replace(again, text=f"{failed}; retried: {again.text}") if isinstance(again, MootFailure) else again

    def entries(self, subject: str) -> list[DecideEntry] | MootFailure:
        facts = self._active_facts(subject, "search", _CEILING_S)
        if isinstance(facts, MootFailure):
            return facts
        return [
            DecideEntry((fact.get("event_time") or "")[:10], fact.get("predicate"), self.team,
                        fact.get("subject", ""), fact.get("object", ""))
            for fact in facts if fact.get("predicate") in _DECISIONS
        ]

    def milestone(self, product: str) -> DecideEntry | MootFailure | None:
        facts = self._active_facts(product, "search", _CEILING_S)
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
