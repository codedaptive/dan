import json
from functools import partial
from pathlib import Path

from dan.landing.absent_parent import AbsentParent
from dan.landing.bad_dependency import BadDependency
from dan.landing.feature_store_fault import FeatureStoreFault
from dan.landing.folders.cut import wo_cut_folder
from dan.landing.landing.workspace import prepare
from dan.landing.shared.commands import die, git, now, out
from dan.runtime.provision import link_team_skills
from dan.landing.wo_trees.links import root_links, warm_clone
from dan.landing.wo_trees.name_child import name_child
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cut_task(ports: LandingPorts, team: Team, wo: str, goal: str | None, done: str | None) -> tuple[str, str, bool]:
    """The goal and done a [land] v55 cut keeps in its record (SPEC v5.5 §4 step 1), and whether the live record
    already holds both, so the cut is the same request cut again. A value given (not blank) is kept exactly as given;
    a missing or blank one comes from the request's earlier record (the live one, else the <wo>.retired.json a join
    leaves, read only when needed), and only when that record holds both. One that neither gives refuses the
    cut, naming each missing flag, before anything is made."""

    def filled(value):
        return bool(value and value.strip())

    live = team.wo_file(wo)
    rec = json.loads(ports.files.read_text(live)) if ports.files.exists(live) else {}
    recut = filled(rec.get("goal")) and filled(rec.get("done"))
    given = {"goal": goal, "done": done}
    if not ports.files.exists(live) and not all(map(filled, given.values())):
        retired = live.with_suffix(".retired.json")
        rec = json.loads(ports.files.read_text(retired)) if ports.files.exists(retired) else {}
    earlier = rec if filled(rec.get("goal")) and filled(rec.get("done")) else {}
    kept = {key: value if filled(value) else earlier.get(key) for key, value in given.items()}
    missing = [f"--{key}" for key, value in kept.items() if not filled(value)]
    if missing:
        die(
            ports,
            f"wo-cut {wo}: missing {' and '.join(missing)}: a request is cut with its goal and how to tell it is done",
        )
    return kept["goal"], kept["done"], recut


def cut_zone(ports: LandingPorts, team: Team, zone: str, wo: str, staff_as_orc: bool, recut: bool = False) -> str:
    """The zone a new work order is cut in; refuses an unknown zone and a work order that exists. A recut (a v55
    request whose live record already holds its goal and done, cut again: SPEC v5.5 §4 step 1) passes only when the
    live record's own zone is the zone cut and its request folder there is gone, so a cut never writes over the record
    of a request whose folder is still there, nor moves a request to another zone."""
    if staff_as_orc and zone not in team.zones:
        zone = "orc"  # a staff session's work order (designer, Kong): the orchestrator's walls
    if zone not in team.zones and zone != "orc":
        die(ports, f"unknown zone {zone}; zones: {', '.join(sorted(team.zones))}")
    if ports.files.exists(team.wo_file(wo)) and not (
        recut and team.wo(wo).get("zone") == zone and not ports.files.exists(team.root / "wo" / zone / wo)
    ):
        die(ports, f"work order {wo} exists")
    return zone


def cmd_wo_cut(ports: LandingPorts, team, a):
    """Off [land] v55, a git worktree and branch; on, a ccwuji request folder (§3) whose record keeps the request's
    goal and done (§4 step 1: cut_task, which refuses a cut without them before anything is made; a staff session's
    cut needs neither and keeps those given). With --parent the request is first named a child of that feature, with
    the producers --depends-on names (§17). Prints the path, its only stdout. Exit 3: a bad dependency or a conflict,
    4: the parent is not recorded, 5: the feature store failed."""
    staff_as_orc = getattr(a, "staff_as_orc", False)
    if not team.v55:
        wo_cut_git(ports, team, a.zone, a.wo, staff_as_orc)
        return
    parent, dependencies = getattr(a, "parent", None), tuple(getattr(a, "depends_on", None) or ())
    if dependencies and parent is None:
        die(ports, f"wo-cut {a.wo}: --depends-on needs --parent", 2)
    goal, done, recut = getattr(a, "goal", None), getattr(a, "done", None), False
    if not staff_as_orc:
        goal, done, recut = cut_task(ports, team, a.wo, goal, done)
    try:
        zone = cut_zone(ports, team, a.zone, a.wo, staff_as_orc, recut)
        if parent is not None:
            name_child(ports, a.wo, parent, zone, dependencies)
        path = wo_cut_folder(ports, team, zone, a.wo, getattr(a, "paths", None), goal, done, parent)
    except (BadDependency, AbsentParent, FeatureStoreFault) as e:
        die(ports, f"wo-cut {a.wo}: {e}", e.exit_code)
    except (JjError, ValueError) as e:
        die(ports, f"wo-cut {a.wo}: {e}", 3 if (getattr(e, "answer", None) or {}).get("exit") == 3 else 1)
    ports.emit(path)


def wo_cut_git(ports: LandingPorts, team: Team, zone: str, wo: str, staff_as_orc: bool = False) -> Path:
    """A work order tree: a git worktree and branch wo/<zone>/<wo> from integration's tip. Prints its path."""
    zone = cut_zone(ports, team, zone, wo, staff_as_orc)
    path = team.root / "wo" / zone / wo
    branch = f"wo/{zone}/{wo}"
    clear_stale_branch(ports, team, branch, wo, path)
    root_links(ports, team, path)
    git(ports, team.repo, "worktree", "add", "-q", "-b", branch, str(path), team.integration)
    ports.warm_itest(team.root, path, partial(warm_clone, ports))
    prepare(ports, team, path)
    # Q-58 (D362): the build output the warm clone and prepare brought stays out of Time Machine; the hourly sweep
    # marks what the tree's builds make later.
    ports.exclude_build_dirs(path)
    # The record first: a step after it that fails or is killed leaves a work order that can be retired, not a tree
    # nobody knows (moot, 2026-11-09: the index step ran past 120 s twice and left two unregistered AriaMcpKit trees).
    team.save_wo(
        {
            "wo": wo,
            "zone": zone,
            "tree": str(path),
            "branch": branch,
            "cut": now(ports),
            "base": out(ports, team.repo, "rev-parse", team.integration),
        }
    )
    _, refused = link_team_skills(ports, path, team.root / "team" / "claude" / "skills")
    if refused:
        ports.emit(
            f"team skills not linked (the repo's .gitignore would show them): {', '.join(refused)}", file=ports.stderr()
        )
    ports.emit(path)
    return path


def clear_stale_branch(ports: LandingPorts, team, branch: str, wo: str, path: Path) -> None:
    """A branch a cut left with no record and no tree (a checkout that died: moot #3887, 2026-11-11, the disk was
    full) holds nothing beyond integration: it is kept as refs/archive/wo/<wo> and removed, so the cut can go on.
    One with commits of its own, or with a tree, is refused by name."""
    tip = git(ports, team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{branch}", check=False).stdout.strip()
    if not tip:
        return
    on_integration = (
        git(ports, team.repo, "merge-base", "--is-ancestor", tip, team.integration, check=False).returncode == 0
    )
    if ports.files.exists(path) or not on_integration:
        die(
            ports,
            f"branch {branch} exists with {'a tree at ' + str(path) if ports.files.exists(path) else 'commits of its own'} and no "
            f"work order record; retire or rename it first (codeteam-land {team.manifest} wo-retire {wo}).",
        )
    git(ports, team.repo, "update-ref", f"refs/archive/wo/{wo}", tip)
    git(ports, team.repo, "worktree", "prune", check=False)
    git(ports, team.repo, "branch", "-D", branch)
    ports.emit(
        f"{wo}: an earlier cut left branch {branch} with nothing of its own; it is kept as refs/archive/wo/{wo} "
        "and cut again",
        file=ports.stderr(),
    )
