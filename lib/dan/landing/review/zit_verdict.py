def zit_verdict(row: dict, zone: str) -> bool | None:
    if row.get("zit") != f"zone/{zone}" or "passed" not in row:
        return None
    return row["passed"] is True
