# stamp_sources: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stamp_sources(team: Team, logs: dict) -> str:
    """Where each line a stamp adds to a changelog comes from, for the note when the after step refuses one. The text
    a refusal quotes was written by someone else: moot #3980, 2026-11-12, a line naming `docs/_public` came from
    Kong's changelog entry file, which no record the orchestrator searched held, and every later stamp would fail on
    it."""
    ledger = guard_ledger(team)
    parts = []
    for file, log in sorted(logs.items()):
        src = []
        for row in sorted(log["wos"], key=lambda row: row["time"]):
            path = Path(os.path.expanduser(ledger), "changelog", f"{row['wo']}.md") if ledger else None
            src.append(f"{row['wo']} ({path if path and path.exists() else 'its first commit subject'})")
        src += [f"the changelog section moved from {doc}" for doc, _ in log["moved"]]
        if src:
            parts.append(f"{file} takes {', '.join(src)}")
    return ("Its entries: " + "; ".join(parts) + ". " if parts else "") + \
        "Reword the one the refusal names; the next promotion stamps the owed documents again."
