from __future__ import annotations

import re
from pathlib import Path

# The patrol's WAIT_STAGE (bin/land_v55/session/runtime/_constants.py), restated: it lives in bin/codeteam's
# namespace, not this one. A row staged with one of these words waits on something outside the lane, or its lead
# has handed back, so no lead is working in its tree.
WAIT_STAGE = re.compile(r"(blocked|waits|waiting|held|handed|accepted)\b", re.I)


def lead_running(team: Team, rec: dict) -> bool:
    """Whether a lead is working in the request folder rec["tree"]: the zone's lane ledger has a row
    `name · stage · trees`, read as the patrol's lane_work reads it, whose comma-listed trees name that folder and
    whose stage is neither "queued" nor a WAIT_STAGE word. The ledger is workcrews/<zone>/.ledger.md under team.root:
    a v5.5 request folder belongs to a zone-folder lane (no `ref`, session/manifest/_zone_folder_lane.py), whose
    ledger folder is its lane_dir. A tree token names the folder as a path, or, with no "/", by its work order's
    name or agent id under team.root/wo/<zone>, the forms of the patrol's _lead_paths (session/runtime/_lead_paths.py)
    that reach the only place a v5.5 request folder lives; its lane requests/ and repo worktree forms are not read
    (_candidates). A missing ledger means no lead is running."""
    ledger = team.root / "workcrews" / rec["zone"] / ".ledger.md"
    if not ledger.is_file():
        return False
    tree = Path(rec["tree"]).resolve()
    for line in ledger.read_text(errors="ignore").splitlines():
        parts = [part.strip() for part in line.split("·")]
        if len(parts) != 3 or parts[1] == "queued" or WAIT_STAGE.match(parts[1]):
            continue
        tokens = filter(None, map(str.strip, parts[2].split(",")))
        if any(path.resolve() == tree for token in tokens for path in _candidates(team, rec["zone"], token)):
            return True
    return False


def _candidates(team: Team, zone: str, token: str) -> list[Path]:
    """The folders a ledger tree token may name: the token as a path; for a token with no "/", also
    team.root/wo/<zone>/<token> and .../agent-<token> (a token already starting "agent-" as it is), the forms of
    _lead_paths under team.root/wo/<zone>."""
    if "/" in token:
        return [Path(token)]
    wo_root = team.root / "wo" / zone
    agent = token if token.startswith("agent-") else f"agent-{token}"
    return [Path(token), wo_root / token, wo_root / agent]
