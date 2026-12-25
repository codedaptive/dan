from dan.model.moot_failure import MootFailure


def matching_id(facts: list[dict], arguments: dict, old_ids: list[str] | None = None) -> str | MootFailure | None:
    for fact in facts:
        fact_id = fact.get("fact_id")
        if old_ids is not None and (not fact_id or fact_id in old_ids):
            continue
        if all(fact.get(k) == v for k, v in arguments.items()):
            return fact_id or MootFailure("search: matching fact has no id")
    return None
