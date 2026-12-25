from dan.model.moot_failure import MootFailure


def active_facts(reply: dict, step: str, page: int) -> list[dict] | MootFailure:
    data = reply.get("data")
    facts = data.get("facts") if isinstance(data, dict) else None
    if not isinstance(facts, list):
        return MootFailure(f"{step}: no facts in reply", kind="missing-data", caller=step)
    completeness = (reply.get("meta") or {}).get("completeness", "complete")
    if completeness != "complete":
        return MootFailure(f"{step}: {completeness}; facts were not read in full", caller=step)
    if len(facts) >= page:
        return MootFailure(f"{step}: full page; facts were not read in full", caller=step)
    return [fact for fact in facts if fact.get("state") == "active"]
