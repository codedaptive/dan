from collections.abc import Callable, Iterable

from dan.model.errors import NetworkError
from dan.model.retire_outcome import RetireOutcome
from dan.model.team_memory_error import TeamMemoryError


def _read_back(call: Callable[..., dict], subject: str, fact_id: str, failure: str) -> RetireOutcome:
    try:
        reply = call("moot_fact_timeline", subject=subject, structured=True)
    except TeamMemoryError as exc:
        return RetireOutcome("unknown", fact_id, f"{failure}; read-back failed: {exc}")
    return _from_timeline(reply, fact_id, failure)


def _from_timeline(reply: dict, fact_id: str, failure: str) -> RetireOutcome:
    if not isinstance(reply.get("meta", {}), dict):
        return RetireOutcome("unknown", fact_id, f"{failure}; read-back: invalid meta object")
    facts = reply["data"].get("facts")
    if not isinstance(facts, list) or not all(isinstance(fact, dict) for fact in facts):
        return RetireOutcome("unknown", fact_id, f"{failure}; read-back: missing or invalid facts list")
    target = next((fact for fact in facts if fact.get("fact_id") == fact_id), None)
    if target is None:
        return RetireOutcome("unknown", fact_id, f"{failure}; read-back: fact {fact_id} not found")
    state = target.get("state")
    if state in ("withdrawn", "retired"):
        return RetireOutcome("settled", fact_id, f"{failure}; read-back: fact {fact_id} is {state}")
    if state == "active":
        return RetireOutcome("still active", fact_id, f"{failure}; fact {fact_id} is still active")
    return RetireOutcome("unknown", fact_id, f"{failure}; read-back: unexpected state {state!r}")


def retire_read_back(call: Callable[..., dict], subject: str, old: Iterable[dict], new_id: str) -> list[RetireOutcome]:
    outcomes = []
    reason = f"Replaced by fact {new_id}."
    for fact in old:
        fact_id = fact["fact_id"]
        try:
            call("moot_retire_fact", fact_id=fact_id, reason=reason)
        except TeamMemoryError as exc:
            failure = f"retire failed: {exc}"
            cause = exc.__cause__
        else:
            continue
        outcome = _read_back(call, subject, fact_id, failure)
        if outcome.state == "still active" and isinstance(cause, NetworkError) and cause.status is None:
            try:
                call("moot_retire_fact", fact_id=fact_id, reason=reason)
            except TeamMemoryError as retry:
                outcome = _read_back(call, subject, fact_id, f"{failure}; retried: {retry}")
            else:
                outcome = RetireOutcome("settled", fact_id, f"{failure}; retried successfully")
        outcomes.append(outcome)
    return outcomes
