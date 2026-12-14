def check_seen(self, meta: dict, st: dict) -> None:
    mid = meta["mid"]
    row = self.store.get(mid)
    rec = st.get(meta["key"], {})
    if not meta["seen"] and row and row["state"] == "delivered" and (
            meta.get("stale") is None or row["attempts"] != meta["stale"]) and (
            mid in (rec.get("last_mids") or []) or mid in (rec.get("startup_mids") or [])):
        meta["seen"] = True
