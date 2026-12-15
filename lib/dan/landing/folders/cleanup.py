from __future__ import annotations

import json
from errno import ENOENT
from pathlib import Path

from dan.landing.folders.changes import own_work_tree, uncommitted
from dan.landing.folders.remove import remove_request_tree
from dan.landing.folders.retirement import gone_workspace, retire_request
from dan.manifest.reader import runs_ccjin
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def remove_joined(ports: LandingPorts, team: Team, zone: str) -> None:
    """Remove the zone's joined request folders through remove_request_tree and retire their records once it
    returns. A folder with uncommitted work stays (its root test records are not work, as for join: the removal
    deletes them; for a team that runs ccjin, runs_ccjin, they are work, as for its join), and so does one git cannot
    read as its own work tree (its changes cannot be checked; folder-remove --force removes it, or with no flag
    retires it when gone_workspace names the folder); both keep their records live and the pass goes on. So does
    one remove_request_tree dies on (a guard file it cannot read, or a folder still there after the removal): die
    wrote why, one line names it kept, and the pass goes on, so a zit that passed does not end in an exit. A
    record that vanishes or is torn as it is read is skipped. A JjError or an OSError from the removal prints
    `kept <wo>: <error>`, leaves the folder and its record live, and the pass goes on."""
    ccjin = runs_ccjin(team)
    for path in sorted(ports.files.glob(team.dir / "wo", '*.json')):
        if path.name.endswith((".landed.json", ".retired.json")):
            continue
        # Safe to skip: other zones' zits, joins, folder-remove and wo-retire retire records without this zone's lock,
        # and a join writes its record after it leaves it; a skipped record that is joined stays for the next pass.
        try:
            rec = json.loads(ports.files.read_text(path))
        except (OSError, ValueError) as exc:
            if isinstance(exc, OSError) and exc.errno != ENOENT:
                raise
            continue
        if rec.get("zone") != zone or "workspace" not in rec or "joined" not in rec:
            continue
        tree = Path(rec["tree"])
        if ports.files.is_dir(tree) and not own_work_tree(ports, tree):
            print(f"kept {rec['wo']}: cannot check for changes in {rec['tree']}; folder-remove {rec['wo']} "
                  f"{'retires it' if gone_workspace(ports, tree) else '--force removes it'}")
            continue
        if uncommitted(ports, rec, except_records=not ccjin):
            print(f"kept {rec['wo']}: uncommitted changes in {rec['tree']}")
            continue
        finish_joined_folder(ports, team, rec, "zit")


def finish_joined_folder(ports: LandingPorts, team: Team, rec: dict, by: str) -> None:
    """Remove a joined request's folder and retire its record. A failed removal prints `kept
    <wo>: <reason>` and leaves the record live with "joined" for zit's remove_joined; the join stands either way."""
    try:
        remove_request_tree(ports, team, rec)
    except (JjError, OSError) as e:
        reason = str(e)
    except SystemExit:
        reason = f"{rec['tree']} not removed"
    else:
        retire_request(ports, team, rec, by, quiet=by == "join")
        return
    print(f"kept {rec['wo']}: {reason}")
