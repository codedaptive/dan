# release_conflict_holds: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def release_conflict_holds(team: Team) -> None:
    """Lift each conflict hold (conflict_hold) none of whose held_for work orders is a member of a queued entry any
    more: they landed or bounced, so queue-run tries the held set again. An entry without held_for is never touched."""
    queued = {p: json.loads(p.read_text()) for p in entries(team)}
    held = {p: e for p, e in queued.items() if "held_for" in e}
    if not held:
        return
    members = {wo for e in queued.values() for wo, _ in entry_members(e)}
    for p, e in held.items():
        if not members & set(e["held_for"]):
            e.pop("hold", None)
            del e["held_for"]
            p.write_text(json.dumps(e, indent=1) + "\n")
