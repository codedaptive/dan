from dan.model.moot_failure import MootFailure

from .only_active import only_active
from .reply_facts import reply_facts


def active_facts(reply: dict, step: str, page: int) -> list[dict] | MootFailure:
    facts = reply_facts(reply, step)
    if isinstance(facts, MootFailure):
        return facts
    if len(facts) >= page:
        return MootFailure(f"{step}: full page; facts were not read in full", caller=step)
    return only_active(facts)
