from __future__ import annotations

from collections.abc import Iterable


def record_delivery(rec: dict, mids: Iterable[int], address: str, path: str | None = None) -> None:
    entries = {entry["mid"]: entry for entry in rec.get("deliveries", ())}
    for mid in mids:
        previous = entries.pop(mid, None)
        entries[mid] = {"mid": mid, "address": address, "attempt": previous["attempt"] + 1 if previous else 1}
        if path:
            entries[mid]["path"] = path
    rec["deliveries"] = list(entries.values())
