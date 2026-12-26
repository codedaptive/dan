def only_active(facts: list[dict]) -> list[dict]:
    return [fact for fact in facts if fact.get("state") == "active"]
