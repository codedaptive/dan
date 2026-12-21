def g7_failed(rec: dict) -> bool:
    return "g7_tested" not in rec and bool(rec.get("result_ids") or rec.get("g7_jin_failed"))
