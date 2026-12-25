from __future__ import annotations

from dan.runtime.lanes import Lanes

import re
import sys

from dan.ports.session import RuntimePorts, Session
from dan.runtime.git import (
    git,
    head_branch,
    is_dirty,
)

# Trailers codeteam writes itself, which a squash never carries: the squash's own (Feature, Lane, Untested,
# Squashes) and accept's working records (Request, Worktree: K-764, Bob 2026-10-28, option a). Everything a
# lane wrote, such as push-checks' reasons, is carried (PC1).
OWN_TRAILERS = {"feature", "features", "lane", "untested", "squashes", "request", "worktree"}
FEATURE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
FEATURE_TRAILER = re.compile(r"^Feature: *(\S+)", re.M)
FEATURE_SUBJECT = re.compile(r"\(feature ([A-Za-z0-9][A-Za-z0-9._-]*)\)")
LANE_TRAILER = re.compile(r"^Lane: *(\S+)", re.M)


def check_feature(f):
    if not FEATURE_RE.match(f):
        sys.exit(f"feature name '{f}': use letters, digits, dot, dash and underscore")
    return f


def feature_rec(team, f):
    return team.setdefault("features", {}).setdefault(f, {"state": "lanes", "lanes": [], "exchange": []})


def lane_worktree(session: Session, t, team, lane):
    ports = session.ports
    if lane not in team["lanes"]:
        sys.exit(f"unknown lane '{lane}'")
    if team["lanes"][lane].get("ref"):
        sys.exit(f"lane '{lane}' is pinned to a ref; it has no branch to move")
    wt = Lanes.lane_wt(session, t, lane, team["lanes"][lane])
    if head_branch(ports, wt) != t.prefix + lane:
        sys.exit(f"{wt} is not on {t.prefix + lane}")
    return wt


def tier_worktree(ports: RuntimePorts, t, tier):
    if t.lab:
        sys.exit(f"lab teams have no {tier} step; lanes push straight to {t.base}")
    wt = t.tier_wt(tier)
    if head_branch(ports, wt) != t.tier_branch(tier):
        sys.exit(f"{wt} is not on {t.tier_branch(tier)}")
    return wt


def unit_worktree(session: Session, t, team, lane, feature):
    ports = session.ports
    lane_worktree(session, t, team, lane)
    wt = t.unit_wt(lane, feature)
    if not ports.files.exists(wt):
        sys.exit(f"no worker worktree for feature '{feature}' in lane {lane}; "
                 f"create it with `{t.cmd('unit')} {lane} {feature}`")
    if head_branch(ports, wt) != t.unit_branch(lane, feature):
        sys.exit(f"{wt} is not on {t.unit_branch(lane, feature)}")
    return wt


def require_clean(ports: RuntimePorts, wt):
    if is_dirty(ports, wt):
        sys.exit(f"{wt} has uncommitted changes; commit them first")


def require_record(ports: RuntimePorts, t, wt, lane):
    """TF1 (2026-10-25): with push_needs_record set, a push needs a green test record
    for exactly the tree it pushes. The lane's record for its tree before pulling
    exchange in does not count: after the merge, it re-runs the tests post-flight
    chose, on the merged tree, and that run's record is what lets the push through."""
    env = dict(ports.env, **{k: t.expand(v) for k, v in t.env.items()})
    r = ports.proc.capture([str(ports.checkout / 'bin' / 'zone-tool'), 'covered'], cwd=wt, env=env)
    if r.returncode != 0:
        sys.exit(f"push-up refused: {(r.stdout or r.stderr).strip()}\n"
                 f"Run the tests post-flight chose on this tree (make zone-test-one DIR=<pkg> ...), "
                 f"then push again. A change with no tests to run: push-up {lane} ... --untested '<why>'.")


def refuse_if_landing(t, what: str, then: str | None = None) -> None:
    """Refuse this command when [land] is enabled: such a team lands with codeteam-land instead. An optional message
    replaces the default join and squash instruction."""
    if (t.m.get("land") or {}).get("enabled"):
        if then is None:
            then = (f"Join a finished request with: codeteam-land {t.manifest} join <name>, "
                    f"then squash its zone with: codeteam-land {t.manifest} squash <zone>")
        sys.exit(f"{what} is off for this team: it lands with codeteam-land (spec v5.5). {then}")


def changed_paths(ports: RuntimePorts, wt, tgt) -> list[str]:
    """Every path the lane's work changes against `tgt`: what HEAD differs by from the merge base.
    --no-renames: a rename is listed as its deletion and its addition, so both names are checked.
    -z: the names exactly as git records them (no quoting, no stripping). Fails closed: a push whose
    paths cannot be listed is refused, never let through unchecked."""
    mb = git(ports, wt, "merge-base", tgt, "HEAD", check=False)
    base = mb.stdout.strip()
    if mb.returncode or not base:
        sys.exit(f"push-up refused: could not list the changed paths (git merge-base {tgt} HEAD failed in {wt}). Nothing was pushed.")
    r = git(ports, wt, "diff", "--no-renames", "--no-ext-diff", "--no-relative", "--name-only", "-z", base, "HEAD", check=False)
    if r.returncode:
        sys.exit(f"push-up refused: could not list the changed paths (git diff {base} HEAD failed in {wt}). Nothing was pushed.")
    return [p for p in r.stdout.split("\0") if p]


def walls_refusals(ports: RuntimePorts, team_file, lanes, lane, paths, manifest=None) -> list[tuple[str, str]]:
    """The (path, owner) pairs among `paths` that `lane` may not change, in order.
    The rule is dan.paths.walls, the one zone-guard.py uses; this keeps no list of owned paths.
    The lane's facts are the ones the launch script gives the guard: its zone path, its owns and
    team/team.json, plus the team manifest's top-level orchestrator_owns (SPEC v5.5 §20), which refused_by gives
    the orchestrator for every lane. Fails closed when lane_walls cannot be imported."""
    try:
        from dan.paths.walls import refused_by
        load_walls = ports.wall_reader()
    except Exception as e:
        sys.exit(f"push-up refused: lane_walls unavailable at {ports.checkout / 'share'} ({e}). "
                 "The walls check cannot run, so nothing was pushed.")
    rec = lanes[lane]
    walls = load_walls(lane=lane, zone=rec.get("path", ""), owns=rec.get("owns") or [],
                                  team_json=team_file, codeteam_home=ports.checkout, manifest=manifest)
    return [(p, owner) for p in paths if (owner := refused_by(p, walls)) is not None]
