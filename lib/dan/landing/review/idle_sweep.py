import json
from pathlib import Path

from dan.landing.folders.changes import uncommitted
from dan.landing.folders.remove import remove_request_tree
from dan.landing.shared.records import open_records, read_record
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


def _kept_closed(ports, team) -> list[dict]:
    kept = []
    for path in ports.files.glob(team.dir / "wo", "*.retired.json"):
        try:
            rec = read_record(ports.files, path, {})
        except ValueError:
            continue
        if isinstance(rec, dict) and "closed" in rec and "removed_by" not in rec:
            kept.append(rec)
    return kept


def _candidate(ports, team, tree: Path, limit: float):
    workspace = f"rwt-{tree.name}"
    if agent_workspace(workspace):
        return None
    resolved = ports.files.resolve(tree)
    if any(rec.get("tree") and ports.files.resolve(rec["tree"]) == resolved
           for rec in [rec for _, rec in open_records(ports, team)] + _kept_closed(ports, team)):
        return None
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
