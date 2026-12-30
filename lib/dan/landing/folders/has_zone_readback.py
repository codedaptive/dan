def has_zone_readback(rec: dict) -> bool:
    return "push_readback" in rec or "pending_close_ids" in rec or "verified_close" in rec
