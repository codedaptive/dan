from __future__ import annotations

from argparse import Namespace
from pathlib import Path

from dan.landing.folders.given_paths import given_paths
from dan.landing.folders.guards import jj_failures
from dan.landing.folders.ting_stale import ting_stale
from dan.landing.folders.widen import request_folder_target, widen_request_folder
from dan.landing.folders.zones import ccwuji_folder_retry
from dan.landing.shared.commands import die
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def cmd_folder_widen(ports: LandingPorts, team: LandingTeam, a: Namespace) -> None:
    """Widen or check the given paths, defaulting to the request record's target."""
    if not team.v55 or not ports.files.exists(team.wo_file(a.wo)):
        return
    rec = team.wo(a.wo)
    if "workspace" not in rec:
        die(ports,
            f"folder-widen {a.wo}: {a.wo} has no request folder: --tree {a.tree}, recorded tree "
            f"{rec.get('tree', 'none')}",
            2,
        )
    if ports.files.resolve(Path(rec["tree"])) != ports.files.resolve(Path(a.tree)):
        die(ports, f"folder-widen {a.wo}: --tree {a.tree} is not {a.wo}'s request folder {rec['tree']}", 2)
    if a.check:
        return _check(ports, team, rec, a.wo, a.paths)
    what = f"folder-widen {a.wo}"
    with jj_failures(ports, what):
        if a.paths:
            paths = given_paths(ports, team, rec["tree"], a.wo, a.paths)
            added = ccwuji_folder_retry(ports,
                lambda: ports.workflow.widen_folder(rec["tree"], tuple(paths), wait=False), what,
            )
        else:
            added = widen_request_folder(ports, team, rec)
    if added:
        ports.output(f"{a.wo}: folder widened: {', '.join(added)}")
    elif a.paths:
        ports.output(f"{a.wo}: nothing to widen: {len(a.paths)} given paths already in the folder")
    else:
        ports.output(
            f"{a.wo}: nothing to widen: checked {len(rec['paths'])} paths "
            "(own, owned tests, root_files, deps, crates, conftests, generated)"
        )


def _check(ports: LandingPorts, team, rec, wo, paths):
    try:
        target = given_paths(ports, team, rec["tree"], wo, paths) if paths else request_folder_target(ports, team, rec)
        have = set(ports.workflow.sparse_list(rec["tree"]))
        missing = ports.workflow.uncovered_paths(rec["tree"], target, have, rec["paths"], recorded_folders=False)
    except (JjError, ValueError, OSError) as e:
        die(ports, f"folder-widen {wo}: {e}", 3)
    ting_stale(ports, rec, wo)
    if missing:
        ports.output(f"{wo}: paths missing: {', '.join(missing)}")
        raise SystemExit(1)
    ports.output(f"{wo}: nothing missing: checked {len(target)} paths")
