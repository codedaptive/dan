from dan.model.mail import FLAG_NO_WAKE


def wakes(row: dict, rec: dict) -> bool:
    return (
        not row["ride"]
        and not row["flags"] & FLAG_NO_WAKE
        and (not rec.get("refresh_mids") or row["id"] in rec["refresh_mids"])
    )
