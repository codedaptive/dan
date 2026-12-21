import json
from pathlib import Path

from dan.landing.folders.changes import uncommitted
from dan.landing.folders.cleanup import finish_joined_folder
from dan.landing.folders.remove import remove_request_tree
from dan.landing.shared.records import open_records
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam

from .agent_workspace import agent_workspace
from .folder_report import folder_report
from .idle import git_last_activity


def _directories(ports, root):
    for path in sorted(ports.files.glob(root, "*")):
        if not ports.files.is_link(path) and ports.files.is_dir(path):
            yield path


def _candidate(ports, team, tree: Path, limit: float):
    workspace = f"rwt-{tree.name}"
    if agent_workspace(workspace):
        return None
    resolved = ports.files.resolve(tree)
    records = [rec for _, rec in open_records(ports, team)
               if rec.get("tree") and ports.files.resolve(rec["tree"]) == resolved]
    if records:
        if any(not rec.get("joined") or agent_workspace(rec.get("workspace")) for rec in records):
            return None
        return None if uncommitted(ports, records[0], except_records=True) else records[0]
    last, _ = git_last_activity(tree, exact=True, ports=ports)
    if last is None or ports.clock.now() - last <= limit:
        return None
    rec = {"wo": tree.name, "zone": tree.parent.name, "tree": str(tree), "workspace": workspace}
    return None if uncommitted(ports, rec, except_records=True) else rec


def _remove(ports, team, tree, limit):
    rec = _candidate(ports, team, tree, limit)
    if rec is None:
        return None
    size = sum(ports.files.info(path, follow=False).size for path in ports.files.walk_files(tree))
    if rec.get("joined"):
        if not finish_joined_folder(ports, team, rec):
            return None
    else:
        remove_request_tree(ports, team, rec, drop=True)
    return {"folder": str(tree), "bytes": size}


def sweep_idle_folders(team: LandingTeam, *, ports: LandingPorts) -> None:
    limit = float(team.c("idle_hours", 6)) * 3600
    removed = []
    for zone in _directories(ports, team.root / "wo"):
        for tree in _directories(ports, zone):
            try:
                if row := _remove(ports, team, tree, limit):
                    removed.append(row)
            except (JjError, OSError, SystemExit) as error:
                print(f"kept {tree}: {' '.join(str(error).splitlines())}")
    report = {"time": ports.clock.now(), "removed": removed, "bytes": sum(row["bytes"] for row in removed)}
    ports.files.write_atomic(folder_report(team), json.dumps(report) + "\n", durable=True)
