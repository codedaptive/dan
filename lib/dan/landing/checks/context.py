"""tool_check_key: the work order key the tool-check command files its findings under."""

from __future__ import annotations

from pathlib import Path

from dan.buildq.read_json import read_json
from dan.landing.land_files import (
    INTEGRATION_FOLDER,
    LANDING_FILE,
)
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def tool_check_key(ports: LandingPorts, team: Team, top: Path, wo: str | None) -> str:
    """The findings key for a check run at top, and the work order its result is recorded under (record_tool_check): wo when it is a non-empty str; else the "wo" of the first work order
    record (land/wo/*.json, in sorted name order) whose "tree" resolves to top, a record that does not parse or lacks
    either key skipped; else, when top is the team's integration folder and the waiting landing record is a JSON
    object, the change ID of its first member (landing_members' approval order), so a check in G7 files under a squash
    that waits for the verdict; else top's folder name."""
    if isinstance(wo, str) and wo:
        return wo
    here = ports.files.resolve(top)
    for path in sorted(ports.files.glob((team.dir / "wo"), "*.json")):
        rec = read_json(ports.files, path)
        if isinstance(rec, dict) and "tree" in rec and "wo" in rec and ports.files.resolve(Path(rec["tree"])) == here:
            return rec["wo"]
    if here == ports.files.resolve((team.root / INTEGRATION_FOLDER)):
        rec = read_json(ports.files, team.dir / LANDING_FILE)
        if isinstance(rec, dict):
            return ports.landing_members(rec)[0]["change_id"]
    return top.name


def tool_check_base(ports: LandingPorts, team: Team, top: Path) -> str:
    """The commit the tree at top was cut from or last moved onto: the "zone_boundary" of the first work order record
    (land/wo/*.json, in sorted name order) whose "tree" resolves to top and whose zone_boundary is a non-empty str, a
    record that does not parse skipped (a request folder); else, when top is the team's integration folder and the
    waiting landing record is a JSON object with a str "base", that base (G7, the base g7_commands reaches from); else
    (a zone folder, or the integration folder with no waiting landing record) `git merge-base HEAD <ref>` run in top.
    On a v5.5 team ref is the manifest's base branch: G7 judges from the base branch, and the integration branch can
    sit inside a zone's history above lines G7 still counts, so the check counts every line the zone holds above the
    base, as G7 does. On a v5.4 team ref is team.integration.

    Raises RuntimeError naming the ref and why when git merge-base exits non-zero or cannot be started."""
    here = ports.files.resolve(top)
    for path in sorted(ports.files.glob((team.dir / "wo"), "*.json")):
        rec = read_json(ports.files, path)
        if (
            isinstance(rec, dict)
            and "tree" in rec
            and isinstance(rec.get("zone_boundary"), str)
            and rec["zone_boundary"]
            and ports.files.resolve(Path(rec["tree"])) == here
        ):
            return rec["zone_boundary"]
    if here == ports.files.resolve((team.root / INTEGRATION_FOLDER)):
        rec = read_json(ports.files, team.dir / LANDING_FILE)
        if isinstance(rec, dict) and isinstance(rec.get("base"), str):
            return rec["base"]
    ref = team.m.get("base", "main") if team.v55 is True else team.integration
    try:
        git = ports.run_tool(["git", "merge-base", "HEAD", ref], cwd=top)
    except OSError as e:
        raise RuntimeError(f"git merge-base HEAD {ref}: {e}") from e
    if git.returncode:
        raise RuntimeError(f"git merge-base HEAD {ref} exited {git.returncode}: {git.stderr.strip()}")
    return git.stdout.strip()
