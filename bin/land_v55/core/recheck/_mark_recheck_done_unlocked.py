# _mark_recheck_done_unlocked: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def _mark_recheck_done_unlocked(team: Team, index: int, when: str) -> None:
    """Write completion while the caller holds Lock(team), preserving rows appended by landing."""
    rows = read_recheck(team)
    rows[index]["done"] = when
    path = team.dir / "recheck.jsonl"
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text("".join(json.dumps(row) + "\n" for row in rows))
    os.replace(tmp, path)
