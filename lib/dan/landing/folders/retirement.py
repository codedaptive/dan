from __future__ import annotations

from pathlib import Path

from dan.landing.shared.commands import die, now
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def retire_request(ports: LandingPorts, team: Team, rec: dict, by: str, *, quiet: bool = False,
                   kept: bool = False) -> None:
    """Keep a removed request folder's record as <wo>.retired.json, naming the command that removed it, and print
    "removed request folder ..." unless quiet (the zone push prints its own lines). With kept the
    folder is still there: the record names no remover, so folder-remove can still remove the folder.

    A live record always replaces an existing <wo>.retired.json, since it is the request's current state.
    With no live record and a <wo>.retired.json already there, the request was retired before: nothing is
    written, rec is left as it came, and the kept file is named. A live record that vanishes after the
    save is still retired; any other error removing it is raised.
    """
    live = team.wo_file(rec["wo"])
    retired = live.with_suffix(".retired.json")
    if not ports.open_orders.is_open(team, rec["wo"]) and ports.open_orders.is_retired(team, rec["wo"]):
        print(f"request folder {rec['wo']} already retired: kept {retired.name}")
        return
    rec["retired"] = now(ports)
    if not kept:
        rec["removed_by"] = by
    save_record(ports, retired, rec)
    ports.files.remove(live, missing_ok=True)
    if not quiet:
        print(f"removed request folder {rec['wo']} ({rec['workspace']})")


def retired_folder_record(ports: LandingPorts, team: Team, wo: str) -> tuple[dict, Path | None]:
    """The record folder-remove works from, and the path of <wo>.retired.json when that is where it came from (None
    for a live record). With no live record, a retired record is read instead. Refused for a record with no
    workspace, and for a retired record whose folder was already removed."""
    retired = team.wo_file(wo).with_suffix(".retired.json")
    from_retired = not ports.open_orders.is_open(team, wo) and ports.open_orders.is_retired(team, wo)
    rec = ports.open_orders.read_retired(team, wo) if from_retired else team.wo(wo)
    if "workspace" not in rec:
        die(ports, f"{wo} is not a request folder: wo-retire removes it")
    if "removed_by" in rec and from_retired:
        die(ports, f"{wo} was already removed by {rec['removed_by']}")
    return rec, retired if from_retired else None


def gone_workspace(ports: LandingPorts, tree: Path) -> bool:
    """Whether tree is a folder whose request work tree is gone: a real directory (not a symlink) with no .git entry,
    so git cannot remove it."""
    marker = tree / ".git"
    return (ports.files.is_dir(tree) and not ports.files.is_link(tree)
            and not ports.files.is_link(marker) and not ports.files.exists(marker))


def mark_removed(ports: LandingPorts, rec: dict, retired: Path) -> None:
    """Keep the original retirement time and reason when removing its folder later."""
    rec["removed_by"] = "folder-remove"
    rec["folder_removed"] = now(ports)
    save_record(ports, retired, rec)
