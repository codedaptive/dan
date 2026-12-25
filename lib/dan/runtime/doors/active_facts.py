from dan.model.moot_failure import MootFailure

from .reply_facts import reply_facts


def active_facts(reply: dict, step: str, page: int) -> list[dict] | MootFailure:
    facts = reply_facts(reply, step)
    if isinstance(facts, MootFailure):
        return facts
    if len(facts) >= page:
        return MootFailure(f"{step}: full page; facts were not read in full", caller=step)
    return [fact for fact in facts if fact.get("state") == "active"]
