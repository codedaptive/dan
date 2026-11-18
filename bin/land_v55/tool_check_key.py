"""tool_check_key: the work order key the tool-check command files its findings under."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def tool_check_key(team: Team, top: Path, wo: str | None) -> str:
    """The findings key for a check run at top: wo when it is a non-empty str; else the "wo" of the first work order
    record (land/wo/*.json, in sorted name order) whose "tree" resolves to top, a record that does not parse or lacks
    either key skipped; else, when top is the team's integration folder and the waiting landing record is a JSON
    object, the change ID of its first member (landing_members' approval order), so a check in G7 files under a squash
    that waits for the verdict; else top's folder name."""
    if isinstance(wo, str) and wo:
        return wo
    here = top.resolve()
    for path in sorted((team.dir / "wo").glob("*.json")):
        rec = _json(path)
        if isinstance(rec, dict) and "tree" in rec and "wo" in rec and host.Path(rec["tree"]).resolve() == here:
            return rec["wo"]
    if here == (team.root / host.INTEGRATION_FOLDER).resolve():
        rec = _json(team.dir / host.LANDING_FILE)
        if isinstance(rec, dict):
            return host.landing_members(rec)[0]["change_id"]
    return top.name


def _json(path: Path) -> object:
    """path's JSON, or None when it is missing or does not parse."""
    try:
        return host.json.loads(path.read_text())
    except (OSError, ValueError):
        return None
