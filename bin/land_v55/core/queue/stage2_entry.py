# stage2_entry: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stage2_entry(team: Team, wo: str, members: list[tuple[dict, str | None]], base: str, zones: list[str],
                 queued: str, label: str | bool) -> tuple[str, dict]:
    """The note Stage 2's queued line ends with, and the set's queue entry. A set that builds owes Stage 2's
    integration step over its files, which queue-run runs once per batch at landing (rule 13, D554); a set that
    skipped its build owes it only for its tests moved into integration (D576), so a docs-only or comment-only set,
    or one whose moves are all into validation, owes none."""
    files = sorted({path for rec, _ in members for path in rec["files"]})
    entry = queue_entry(wo, members[0][0]["tip"], base, zones, queued, [(rec["wo"], rec["tip"]) for rec, _ in members],
                        files=None if label else files)
    if not label:
        return "; integration step owed at landing", entry
    for rec, _ in members:
        owe_member_moves(team, entry, rec, rec.get("moved_tests", []))
    return f" ({label})", entry
