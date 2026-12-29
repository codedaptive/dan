from dan.model.errors import JjError


def recorded_evidence_names(answer: dict, commit: str) -> frozenset[str]:
    records = answer.get("records")
    if not isinstance(records, list) or not all(
        isinstance(record, dict) and isinstance(record.get("name"), str) for record in records
    ):
        raise JjError(f"ccwuji evidence list {commit}: unreadable records")
    return frozenset(record["name"] for record in records)
