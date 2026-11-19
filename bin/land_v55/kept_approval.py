from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def kept_approval(team: Team, change_id: str, approved: str, current: str, cfg: Path) -> tuple[str, str] | None:
    """Whether the approval at approved still holds at current, as (how, since) for the re-record: ("re-record",
    approved) when the diff is unchanged since (settled S-3); ("re-record-fix", reviewed) when the approval records
    Kong's fix and the interdiff from the commit he reviewed to the change is exactly that fix, as text; else None."""
    if host.codeteam_jj.unchanged_since(team.repo, change_id, approved, config=cfg):
        return "re-record", approved
    record = host.approval_record(team, change_id) or {}
    reviewed, fix = record.get("reviewed"), record.get("fix")
    if not (isinstance(reviewed, str) and isinstance(fix, str) and fix):
        return None
    if host.codeteam_jj.show(team.repo, change_id, config=cfg, approved=reviewed) != fix:
        return None
    return "re-record-fix", reviewed
