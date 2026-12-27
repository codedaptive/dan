from __future__ import annotations

from contextlib import suppress
from pathlib import Path

import dan.landing.folders.coordinators as folders_coordinators
from dan.failures.append_unless_logged import append_unless_logged
from dan.landing.folders.folder_readers import folder_readers
from dan.landing.folders.land_findings import land_findings
from dan.landing.folders.retirement import mark_removed, retire_request
from dan.landing.folders.ting_index import forget_folder
from dan.landing.folders.unique_files import unique_files
from dan.landing.shared.commands import die, now
from dan.landing.shared.fault_notice import fault_notice
from dan.landing.shared.records import save_record
from dan.paths.fault_log import fault_log_path
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def retire_gone_workspace(ports: LandingPorts, team: Team, rec: dict, retired: Path | None, unreadable: str) -> None:
    """Retire the record of a request whose folder git cannot read (gitless_reason's unreadable), carrying the land
    records' findings in it. It dies, changing nothing, for a folder outside the team's wo/ folder or one still in
    use (folder_readers). The folder is deleted only when a request tip holds every file in it (unique_files);
    otherwise it is kept, and its paths are named in the record, on stdout and in the fault log."""
    tree = Path(rec["tree"])
    wo_root = ports.files.resolve(team.root / "wo")
    if wo_root not in ports.files.resolve(tree).parents:
        die(ports, f"{rec['wo']}: {tree} is not inside {wo_root}; not removed")
    if readers := folder_readers(ports, team, rec, tree):
        die(ports, f"{rec['wo']}: {tree} kept, nothing recorded; still read by {', '.join(readers)}")
    rec["findings"] = land_findings(ports, team, rec, unreadable)
    has_tip, unique = unique_files(ports, team, rec, tree)
    request = f"retired request {rec['wo']} ({rec['workspace']}): {tree}"
    if has_tip and not unique:
        save_record(ports, retired or team.wo_file(rec["wo"]), rec)
        forget_folder(ports, tree)
        ports.files.remove_tree(tree)
        if retired is None:
            retire_request(ports, team, rec, "folder-remove", quiet=True)
        else:
            mark_removed(ports, rec, retired)
        print(f"{request} deleted: {unreadable}, and a request tip holds every file")
        return
    named = f"{len(unique)} paths: {', '.join(unique[:10])}"
    kept = (f"{len(unique)} paths no request tip holds: {', '.join(unique[:10])}" if has_tip
            else f"no request branch and no dropped tip to compare, {named}")
    _retire_kept(ports, team, rec, retired, f"folder {tree} kept: {kept}")
    print(f"{request} kept: {kept}")
    owner = folders_coordinators.zone_coordinator(team, rec["zone"])
    with suppress(OSError):
        record = append_unless_logged(ports.files, ports.clock, fault_log_path(ports.home), tool="ccdan", version="unknown",
                                      reason=f"{rec['wo']} folder kept, owner {owner}: {kept}", folder=str(tree),
                                      minutes_lost=0)
        fault_notice(ports, team, record)


def _retire_kept(ports: LandingPorts, team: Team, rec: dict, retired: Path | None, reason: str) -> None:
    """A live record moves to <wo>.retired.json with no removed_by, so a later folder-remove can still delete the
    folder; a record already retired keeps its time and reason and gains only the findings."""
    live = team.wo_file(rec["wo"])
    if retired is None:
        rec["retired"] = now(ports)
        rec["retired_reason"] = reason
    save_record(ports, live.with_suffix(".retired.json"), rec)
    ports.files.remove(live, missing_ok=True)
