import json
import sys
from types import SimpleNamespace

from dan.landing.folders.guards import refuse_request_folder
from dan.landing.landing.workspace import Lock
from dan.landing.positions.guard import positions_hold
from dan.landing.queue.submit import cmd_land
from dan.landing.shared.commands import MADE_BY, NOT_MOVED, die, git, out
from dan.landing.shared.migration import v54_unmoved
from dan.landing.wo_trees.cut import wo_cut_git
from dan.ports.landing import LandingPorts


def cmd_land_one(team, a, *, ports: LandingPorts):
    if v54_unmoved(ports, team):
        die(ports, NOT_MOVED)
    if ports.files.exists(team.wo_file(a.wo)):
        refuse_request_folder(ports, team.wo(a.wo), "land-one lands git work order trees only")
    # land_one takes Lock itself, so the v55 guard's look at the positions takes it first and releases it.
    with Lock(ports, team):
        if positions_hold(ports, team):
            die(ports, "the v55 guard holds the queue: integration or base is off its recorded position")
    sys.exit(ports.land_one(team, a.wo))


def revert_args(parents: list[str]) -> list[str]:
    return ["revert", *(["-m", "1"] if len(parents) == 2 else []), "--no-edit"]


def cmd_revert(team, a, *, ports: LandingPorts):
    rows = [json.loads(line) for line in ports.files.read_text(team.dir / "landed.log").splitlines() if line.strip()]
    row = next((r for r in reversed(rows) if a.wo in r.get("wos", []) and r.get("hash")), None) or \
        die(ports, f"{a.wo} has not landed")
    if git(ports, team.repo, "merge-base", "--is-ancestor", row["hash"], team.integration, check=False).returncode:
        die(ports, f"{a.wo} is not promoted: it cannot be reverted from a tree cut from integration")
    # Inspect before cutting the tree: a squash landing needs no mainline, a two-parent merge needs parent 1.
    args = revert_args(out(ports, team.repo, "rev-list", "--parents", "-n1", row["hash"]).split()[1:])
    rwo = f"revert-{a.wo}"
    wo_cut_git(ports, team, row.get("zone", "orc"), rwo)
    rec = team.wo(rwo)
    env = dict(ports.environment(), GIT_AUTHOR_NAME="codeteam-land", GIT_COMMITTER_NAME="codeteam-land",
               GIT_AUTHOR_EMAIL="codeteam@local", GIT_COMMITTER_EMAIL="codeteam@local")
    git(ports, rec["tree"], *args, row["hash"], env=env)
    # git's own body names the reverted commit id; keep its subject and name the work order instead.
    git(ports, rec["tree"], "commit", "--amend", "-q", "-m",
        out(ports, rec["tree"], "log", "-1", "--format=%B").splitlines()[0] + f"\n\nThis reverts {a.wo}.\n\n" + MADE_BY, env=env)
    rec["made_by"] = "codeteam-land"
    team.save_wo(rec)
    cmd_land(team, argparse_ns(wo=rwo, with_=[], untested=False), ports=ports)


def argparse_ns(**kw):
    return SimpleNamespace(**kw)
