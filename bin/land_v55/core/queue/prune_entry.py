# prune_entry: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def prune_entry(team: Team, p: Path) -> list[str]:
    """Prune one entry; return work orders of an unchecked entry only if it was moved aside (set_aside_entry
    logs the reason)."""
    try:
        entry = json.loads(p.read_text())
        wos = entry["wos"]
        if all(team.wo_file(w).exists() for w in wos):
            if entry_current(entry):
                return []
            if set_aside_entry(team, p, "no current Stage 2 or Stage 3 record; moved to queue-stale"):
                return wos
            return []
        if all((team.dir / "wo" / f"{w}.landed.json").exists() for w in wos):
            p.unlink(missing_ok=True)
            return []
    except (OSError, ValueError, KeyError, TypeError):
        wos = ["(unreadable entry)"]
    if set_aside_entry(team, p, "names work orders with no record; moved to queue-stale"):
        try:
            team.notify(team.c("orchestrator", "orc"), "NOTE",
                        f"A landing queue entry named work orders with no record ({', '.join(map(str, wos))}); it is moved "
                        f"to {team.dir / 'queue-stale' / p.name} and the queue goes on. Queue the work order again with land if it is real.")
        except OSError:
            pass
    return []
