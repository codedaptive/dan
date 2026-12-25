from pathlib import Path

import dan.landing.folders.membership as folders_membership
import dan.landing.folders.partners as folders_partners
from dan.landing.shared.commands import git
from dan.model.errors import FileError, ProcessError, TextError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def follow_moved_folders(ports: LandingPorts, team: Team, zones: set[str]) -> None:
    """Follow a replay only when the folder and its zone both descend from the new base."""
    if not zones:
        return
    try:
        records = folders_membership.set_live_records(ports, team, set(zones), held=True)
    except (FileError, TextError, OSError) as error:
        ports.emit(f"cannot read live requests after zone moves: {error}", file=ports.stderr())
        return
    for rec in records:
        try:
            base = _verified_base(ports, team, rec)
            if not base:
                continue
            try:
                current = team.wo(rec["wo"])
            except (SystemExit, FileNotFoundError):
                continue
            if current.get("joined") or current.get("tree") != rec["tree"]:
                continue
            current["zone_boundary"] = base
            team.save_wo(current)
        except (FileError, ProcessError, TextError, OSError, ValueError) as error:
            ports.emit(f"{rec['wo']}: zone_boundary not updated: {error}", file=ports.stderr())
            continue
        ports.emit(f"{rec['wo']}: zone_boundary follows its folder onto {base}")


def _verified_base(ports: LandingPorts, team: Team, rec: dict) -> str | None:
    tree = rec.get("tree")
    if not tree or not ports.files.is_dir(Path(tree)):
        return None
    base = folders_partners.wuji_base(ports, tree, settled=True)
    if not base or base == (rec.get("zone_boundary") or rec.get("base")):
        return None
    ancestry = ("merge-base", "--is-ancestor", base)
    if git(ports, tree, *ancestry, "HEAD", check=False).returncode:
        return None
    if git(ports, team.repo, *ancestry, f"refs/heads/zone/{rec['zone']}", check=False).returncode:
        return None
    return base
