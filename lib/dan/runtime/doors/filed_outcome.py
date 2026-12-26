from dataclasses import replace

from dan.model.moot_failure import MootFailure

from .is_no_answer import is_no_answer
from .matching_id import matching_id
from .only_active import only_active
from .reply_facts import reply_facts


def filed_outcome(
    answer: dict | MootFailure, reply: dict | MootFailure, arguments: dict, old_ids: list[str], page: int
) -> str | MootFailure:
    facts = reply if isinstance(reply, MootFailure) else reply_facts(reply, "read-back")
    if isinstance(answer, MootFailure):
        return _settle_failed_file(answer, facts, arguments, old_ids, page)
    filed_id = _filed_id(answer)
    if isinstance(facts, MootFailure):
        return replace(facts, text=f"filed fact {filed_id}; the outcome is unknown: {facts.text}") if filed_id else facts
    active = only_active(facts)
    if filed_id:
        shown = filed_id if any(fact.get("fact_id") == filed_id for fact in active) else None
    else:
        shown = matching_id(active, arguments, old_ids)
    return shown or MootFailure(
        f"read-back: {_full(facts, page)}filed fact{f' {filed_id}' if filed_id else ''} not shown by search; "
        "the outcome is unknown", caller="read-back")


def _filed_id(answer: dict) -> str | None:
    data = answer.get("data")
    return data.get("fact_id") if isinstance(data, dict) else None


def _settle_failed_file(
    answer: MootFailure, facts: list[dict] | MootFailure, arguments: dict, old_ids: list[str], page: int
) -> str | MootFailure:
    unknown = f"{answer.text} ({answer.kind}); the outcome is unknown"
    if isinstance(facts, MootFailure):
        return replace(facts, text=f"{unknown}: {facts.text}")
    landed = matching_id(only_active(facts), arguments, old_ids)
    if landed or not is_no_answer(answer):
        return landed or answer
    return replace(answer, text=f"{unknown}: read-back: {_full(facts, page)}fact not found")


def _full(facts: list[dict], page: int) -> str:
    return "full page; " if len(facts) >= page else ""
