# queue_entry: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def queue_entry(wo: str, tip: str, base: str, zones: Iterable[str], queued: str,
                members: list[tuple[str, str]] | None = None, files: list[str] | None = None) -> dict:
    """files: the files the entry changed, given when it owes Stage 2's integration step, which queue-run runs once
    for every ready entry that owes it ("integration": "owed"; rule 13, D554)."""
    entry = {"wos": [wo], "wo": wo, "tip": tip, "base": base, "zones": sorted(zones),
             "queued": queued, "state": "waiting", "review": "pending"}
    if members is not None and len(members) > 1:
        entry.update(wos=[w for w, _ in members], tips=[[w, t] for w, t in members])
    if files is not None:
        entry.update(integration="owed", files=list(files))
    return entry
