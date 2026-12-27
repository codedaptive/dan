_END_FIELDS = ("ended_at", "exit_code", "delivered_count", "redelivered_count")


def take_end(rec: dict, ended: dict) -> None:
    rec.pop("deliveries", None)
    rec.update({field: ended[field] for field in _END_FIELDS})
    rec["end_reason"] = ended.get("end_reason")
