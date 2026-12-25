from dan.model.moot_failure import MootFailure


def reply_facts(reply: dict, step: str) -> list[dict] | MootFailure:
    if "meta" in reply and not isinstance(reply["meta"], dict):
        return MootFailure(f"{step}: meta is null", kind="missing-data", caller=step)
    data = reply.get("data")
    facts = data.get("facts") if isinstance(data, dict) else None
    if not isinstance(facts, list):
        return MootFailure(f"{step}: no facts in reply", kind="missing-data", caller=step)
    return facts
