from __future__ import annotations

from dan.paths.env_name import env_name
from dan.ports.session import Session

from dan.runtime.lanes import Lanes
from dan.runtime.manifest_env import manifest_env
from dan.runtime.output import Output
from dan.runtime.records import Records
from dan.runtime.roles import Roles
from dan.runtime.say import Say
from dan.runtime.sleep import Sleep
from dan.runtime.worktrees import Worktrees

import sys
from datetime import datetime
from pathlib import Path

from dan.runtime.doors.accept import start_sweep
from dan.runtime.doors.checks import (
    changed_paths,
    check_feature,
    feature_rec,
    lane_worktree,
    refuse_if_landing,
    require_clean,
    require_record,
    unit_worktree,
    walls_refusals,
)
from dan.runtime.doors.squash import (
    carried_trailers,
    originals,
    push_range,
    squash_message,
    squash_onto,
)
from dan.runtime.git import (
    git,
    head_branch,
    out,
)


def cmd_push_up(session: Session, t, args):
    """Squash the lane's work for one feature into one commit on exchange (lab: base).
    First the walls check: a lane that changes a path outside its walls is refused
    whole, --untested or not, with each path and its owner, before anything is written or posted."""
    ports = session.ports
    refuse_if_landing(t, "push-up")
    team = Records.load_team(session, t, write=True)
    f = check_feature(args.feature)
    wt = lane_worktree(session, t, team, args.lane)
    require_clean(ports, wt)
    tgt = t.target
    if out(ports, wt, "rev-list", "--count", f"{tgt}..HEAD") == "0":
        sys.exit(f"nothing to push: the lane has no commits beyond {tgt}")
    refused = walls_refusals(ports, t.team_file, team["lanes"], args.lane, changed_paths(ports, wt, tgt),
                             manifest=t.manifest)
    if refused:
        from dan.paths import walls as lane_walls
        orc = t.orc_name()
        lines = [f"  {p}: {f'orchestrator ({orc})' if o == lane_walls.ORCHESTRATOR else o}" for p, o in refused]
        sys.exit("\n".join([f"push-up refused: lane {args.lane} changes paths outside its walls (ruling R-3):", *lines,
                            "Nothing was pushed. Take those changes off the lane (there is no override). A change another "
                            f"lane or the orchestrator owns goes to {orc} as one NOTE naming the files."]))
    if t.m.get("push_needs_record") and not args.untested:
        require_record(ports, t, wt, args.lane)
    prior = team.get("features", {}).get(f)
    if prior and prior.get("state") != "lanes" and not t.lab:
        # CW2: a commit filed under a feature that has moved on is invisible to
        # integrate, register and promote, and sticks on exchange.
        sys.exit(f"feature {f} has moved on to {prior['state']}; push this work under a new feature name")
    rng = push_range(ports, wt, tgt, args.lane)
    body = originals(ports, wt, rng)
    untested = [f"Untested: {' '.join(args.untested.split())}"] if args.untested else []
    new = squash_onto(ports, t, wt, tgt, squash_message(args.message, body, [f"Feature: {f}", f"Lane: {args.lane}", *untested,
                                                                       *carried_trailers(ports, wt, rng)]))
    if new is None:
        sys.exit(f"{tgt} has moved since your last pull-down. Run:\n  {t.cmd('pull-down')} {args.lane}")
    git(ports, wt, "merge", "--no-edit", "-q", tgt)      # same files: keeps the lane in step
    Worktrees.backup(session, t, t.prefix + args.lane, tgt)
    rec = feature_rec(team, f)
    if args.lane not in rec["lanes"]:
        rec["lanes"].append(args.lane)
    rec["exchange"].append(new)
    # The python3 and git the gate ran with are part of the record, so a Homebrew upgrade shows up as a
    # change in the record, not as a failure.
    rec.setdefault("tool_versions", []).append({"commit": new, "python3": Lanes.tool_version(session, "python3"),
                                                "git": Lanes.tool_version(session, "git")})
    if t.lab:
        rec["state"] = t.base
    Records.save_json(session, t.team_file, team)
    sha = new[:10]
    Say.post(session, t, t.lane_channel(args.lane), Roles.coord_name(args.lane), "PUSHED", t.orc_name(),
         f"{sha} feature {f}: {args.message}")
    Say.post(session, t, t.general, Roles.coord_name(args.lane), "PUSHED", t.orc_name(),
         f"{args.lane} pushed feature {f} to {tgt} as {sha}; lanes waiting on it run pull-down")
    Sleep.tell_waiting_lanes(session, t, team, f, Roles.coord_name(args.lane))
    if t.guard and t.guard in t.assistants and t.guard_per == "push":
        Say.post(session, t, t.assistant_channel(t.guard), Roles.coord_name(args.lane), "REQUEST", t.guard,
             f"review {sha} on {t.exchange}: lane {args.lane}, feature {f}: {args.message}")
    # The pushed work is accepted on exchange: its request worktrees go now, not at the hourly sweep.
    start_sweep(ports, t, args.lane)
    warm_exchange(session, t, args.lane)
    print(f"pushed feature {f} to {tgt} as {sha}", file=session.ports.stdout())


# ---- lanes
def warm_exchange(session: Session, t, lane):
    """After a zone's work lands on exchange, build that zone there in the background
    (BUILD-REBUILD 2.3, 2026-10-23): `make warm-build` compiles its tests through the caches
    in the exchange worktree, so the Swift compile cache holds the newest exchange code and
    exchange's cargo-target (the folder new worktrees copy) is current before any zone needs
    them. Mechanical, no agent; output in <team>/warm-exchange.log. Never blocks the push."""
    ports = session.ports
    team = Records.load_team(session, t)
    zone = team["lanes"].get(lane, {}).get("path", "")
    if not zone or zone == "." or str(t.env.get("MOOT_SWIFT_XCODE", "")) != "1":
        return
    ex = t.ex_wt()
    if not ports.files.is_dir(Path(ex)):
        return
    env = {
        **ports.env,
        **{k: t.expand(v) for k, v in t.env.items()},
        **manifest_env(t.manifest),
        env_name("CODETEAM_ZONE"): zone,
        "MAKEFILES": str(ports.checkout / "zone" / "zone.mk"),
        env_name("CODETEAM_HOME"): str(ports.checkout),
    }
    log = t.home / "warm-exchange.log"
    ports.files.append(log, f"\n== {datetime.fromtimestamp(ports.clock.now()).strftime('%Y-%m-%d %H:%M:%S')} {lane} ({zone})\n")
    ports.proc.spawn_detached(["nice", "-n", "10", "make", "--no-print-directory", "warm-build"], cwd=ex, env=env,
                     log=str(log))
    Output.say_line(session, f"{lane}: warming exchange ({zone}) in the background")


def cmd_pull_down(session: Session, t, args):
    """exchange (lab: base) -> lane; or, with -f, lane -> worker."""
    ports = session.ports
    refuse_if_landing(t, "pull-down")
    team = Records.load_team(session, t)
    if args.feature:
        wt = unit_worktree(session, t, team, args.lane, check_feature(args.feature))
        src = t.prefix + args.lane
    else:
        wt = lane_worktree(session, t, team, args.lane)
        src = t.target
    require_clean(ports, wt)
    r = git(ports, wt, "merge", "--no-edit", "-q", src, check=False)
    if r.returncode:
        files = out(ports, wt, "diff", "--name-only", "--diff-filter=U")
        sys.exit(f"merge of {src} has conflicts in:\n{files}\n"
                 "Resolve them and commit, or run `git merge --abort`.")
    print(f"{head_branch(ports, wt)} is up to date with {src}", file=session.ports.stdout())
