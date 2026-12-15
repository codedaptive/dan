from __future__ import annotations

from pathlib import Path

from dan.landing.folders.guards import jj_failures
from dan.landing.folders.widen import request_folder_target, widen_request_folder
from dan.landing.shared.commands import die
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts


def cmd_folder_widen(ports: LandingPorts, team, a):
    """Widen the work order's request folder to the files its cut's paths (the zone's owns, for a whole-zone cut) and
    its zone's owned test paths now match, its zone's current root_files and deps entries, on a ccjin team the covers
    of the checks those paths fall under, the conftest.py files above its paths and the generated files its changed
    inputs give ([land] generated) (request_folder_target); a zone_folder_paths path its HEAD commit lacks is left out;
    printing the paths added, or, when it adds none, how many paths it checked.
    zone-tool runs it before each check and test submit in a request folder, except under the landing gate or inside a build
    job (lib/dan/zone/widen_request.py), so a request folder cut earlier gains them before
    ZONE_CHECK_CMD or its tests run. That runs it for zone and other folders too, so it returns quietly for a team
    that is not v5.5 or a work order with no file; it exits 2 when the record has no request folder or --tree is not
    it. No land lock: the request folder is its lead's own, and widen_folder only adds; a busy ccwuji folders or op-log
    lock is waited for with one line naming it, outside any codeteam lock (widen_request_folder).
    With --check it writes nothing to the request folder or its record (no widen, no record save): it lists the paths
    of request_folder_target that a widen would still hand widen_folder (uncovered_paths), and exits 0 when none is
    missing, 1 when some are, 2 on the argument refusals above and 3 when it could not check
    (a library failure, a ValueError or an OSError)."""
    if not team.v55 or not ports.files.exists(team.wo_file(a.wo)):
        return
    rec = team.wo(a.wo)
    # Exit 2, codeteam-land's argument error: the caller named a folder this work order does not own.
    if "workspace" not in rec:
        die(ports,
            f"folder-widen {a.wo}: {a.wo} has no request folder: --tree {a.tree}, recorded tree "
            f"{rec.get('tree', 'none')}",
            2,
        )
    if ports.files.resolve(Path(rec["tree"])) != ports.files.resolve(Path(a.tree)):
        die(ports, f"folder-widen {a.wo}: --tree {a.tree} is not {a.wo}'s request folder {rec['tree']}", 2)
    if a.check:
        return _check(ports, team, rec, a.wo)
    with jj_failures(ports, f"folder-widen {a.wo}"):
        added = widen_request_folder(ports, team, rec)
    if added:
        ports.output(f"{a.wo}: folder widened: {', '.join(added)}")
    else:
        ports.output(
            f"{a.wo}: nothing to widen: checked {len(rec['paths'])} paths "
            "(own, owned tests, root_files, deps, covers, conftests, generated)"
        )


def _check(ports: LandingPorts, team, rec, wo):
    # Exit 3, not jj_failures' 1: under --check, 1 means paths are missing, so a target, sparse or history
    # failure must not exit 1.
    try:
        target = request_folder_target(ports, team, rec)
        have = set(ports.workflow.sparse_list(rec["tree"]))
        # The paths widen_request_folder would hand widen_folder; no version gate and no `ccwuji folder refresh`,
        # which widen_folder may run first.
        missing = ports.workflow.uncovered_paths(rec["tree"], target, have, rec["paths"], recorded_folders=False)
    except (JjError, ValueError, OSError) as e:
        die(ports, f"folder-widen {wo}: {e}", 3)
    if missing:
        ports.output(f"{wo}: paths missing: {', '.join(missing)}")
        raise SystemExit(1)
    ports.output(f"{wo}: nothing missing: checked {len(target)} paths")
