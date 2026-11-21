# queue_priorities: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def queue_priorities(team, queued: dict[Path, dict]) -> dict[Path, int]:
    """Each queued entry's priority (entry_priority, D575), from one read of the findings: land-next's "0-" entries
    get -1, ahead of every class. A work order record that cannot be read, or is not an object, fixes nothing."""
    severity = {f["id"]: f["severity"] for f in all_findings(team)
                if f.get("id") and isinstance(f.get("severity"), int)}
    priorities = {}
    for path, entry in queued.items():
        recs = []
        for w in entry.get("wos") or []:
            try:
                rec = json.loads((team.dir / "wo" / f"{w}.json").read_text())
            except (OSError, ValueError, TypeError):
                continue
            if isinstance(rec, dict):
                recs.append(rec)
        priorities[path] = -1 if path.name.startswith("0-") else entry_priority(recs, severity)
    return priorities
