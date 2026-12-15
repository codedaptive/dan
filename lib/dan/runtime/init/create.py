from __future__ import annotations

from dan.ports.session import Session

from dan.runtime.bundle import Bundle
from dan.runtime.lanes import Lanes
from dan.runtime.output import Output
from dan.runtime.packages import Packages
from dan.runtime.provision import Provision
from dan.runtime.records import Records
from dan.runtime.roles import Roles
from dan.runtime.scripts import Scripts
from dan.runtime.worktrees import Worktrees

import sys
from datetime import datetime
from pathlib import Path

from dan.runtime.git import (
    git,
    head_branch,
)
from dan.runtime.init.checks import hand_step_missing
from dan.runtime.init.plan import (
    detached_on_base,
    init_plan,
    init_tiers,
    init_worktrees,
    lane_start,
)
from dan.runtime.init.provision import (
    add_docs_seat,
    add_herdr_team,
    halt_new_team,
    install_catalog,
    make_designer_home,
    run_check_team,
    run_land_entries,
    trust_step,
)


def cmd_init(session: Session, t, args):
    ports = session.ports
    git(ports, t.repo, "rev-parse", "--git-dir")
    v55 = Worktrees.v55_provision(session, t)     # [land] v55's checkout plan; else None
    # G8 leaves a v5.5 live checkout detached at the base (git checkout --detach), which init accepts too.
    if head_branch(ports, t.repo) != t.base and not (v55 and detached_on_base(ports, t)):
        sys.exit(f"{t.repo} must be the checkout of {t.base}; it is on "
                 f"'{head_branch(ports, t.repo) or 'no branch'}'")
    Packages.refuse_unowned_packages(session, t)     # a code package under no lane refuses init, --dry-run too, before any write
    if t.repo != t.design_wt_expected():
        Output.warn(session, f"the base checkout is {t.repo}; the layout puts it at {t.design_wt_expected()}")
    team = Records.load_json(session, t.team_file, {"product": t.product, "lanes": {}})
    base_ref = t.base
    found = Lanes.discover_lanes(session, t, base_ref)
    if args.all_lanes:
        chosen = found
    else:
        names = [x.strip() for x in args.lanes.split(",")] if args.lanes else t.pilot
        if not names and not found:
            names = []          # a team with no lanes yet (its designer works them out)
        elif not names:
            print(f"Discovered {len(found)} lanes: {', '.join(found)}", file=session.ports.stdout())
            sys.exit("Choose lanes with --lanes A,B, a 'pilot' list in the manifest, or --all-lanes.")
        unknown = [n for n in names if n not in found]
        if unknown:
            sys.exit(f"unknown lanes: {', '.join(unknown)}\nknown: {', '.join(found)}")
        chosen = {n: found[n] for n in names}

    print(f"codeteam init {t.product} ({'v5.5' if v55 else t.mode}): repo {t.repo_name}, base {base_ref}", file=session.ports.stdout())
    print(f"  lanes ({len(chosen)}): {', '.join(chosen)}", file=session.ports.stdout())
    print(f"  assistants: {', '.join(t.assistants) or 'none'}; links: {', '.join(t.links) or 'none'}", file=session.ports.stdout())
    print(f"  team folder: {t.root}", file=session.ports.stdout())
    new = not ports.files.exists(t.sessions_file)     # a new team has no sessions file yet; read before anything is written
    stop = hand_step_missing(ports, t)        # steps 1, 2 and 9 (new-team.md): done by hand, checked before any write
    if args.dry_run:
        for path, branch in init_worktrees(session, t, team, chosen, v55):
            print(f"  would create worktree {path} on {branch}", file=session.ports.stdout())
        for line in init_plan(session, t, new):
            print(line, file=session.ports.stdout())
        if stop:
            print(f"  would stop: {stop}", file=session.ports.stdout())
        print("  dry run: nothing changed", file=session.ports.stdout())
        return
    if stop:
        sys.exit(f"init stops at a hand step:\n  {stop}")
    add_docs_seat(ports, t, new)

    for sub in ("roles", "launch"):
        ports.files.ensure_folder(t.home / sub)
    ports.files.touch(t.general)
    install_catalog(session, t)     # step 8: the agents, from the generator or the bundle
    Bundle.seed_claude_home(session, t)
    team["lanes"].update(chosen)
    team["updated"] = datetime.fromtimestamp(ports.clock.now()).isoformat(timespec="seconds")
    Records.save_json(session, t.team_file, team)

    # The branch line: base -> integration -> exchange (factory only), with a checkout of each for a factory team that
    # does not land with codeteam-land (init_tiers: a v5.4 landing team keeps the branches but has no checkouts).
    if v55:
        v55.branch_line(team)
    elif not t.lab:
        Worktrees.ensure_branch(session, t, team, t.integration, t.base)
        Worktrees.ensure_branch(session, t, team, t.exchange, t.integration)
        for tier in init_tiers(t, v55)[1:]:
            Worktrees.ensure_worktree(session, t, team, t.tier_wt(tier), branch=t.tier_branch(tier))
        Worktrees.backup(session, t, t.integration, t.exchange)

    # Tiers with a checkout (init_tiers: design only for a lab, a landing team or under [land] v55); each staff
    # session gets its records folder there.
    for tier in init_tiers(t, v55):
        Provision.provision_claude(session, t, t.tier_wt(tier), t.tier_dir(tier) / "agent-memory")
    for n in t.staff():
        Worktrees.make_session_folders(session, t, n, channel=(n != "orc"))     # the orchestrator's channel is general.log
    make_designer_home(session, t)      # step 10: a designer from day one
    for n in t.assistants:
        if not t.managed(n):
            if not ports.files.exists(t.assistant_home(n)):
                Output.warn(session, f"assistant {n}: {t.assistant_home(n)} does not exist")
            ports.files.touch(t.assistant_channel(n))
            Output.say_line(session, f"assistant {n}: external; channel {t.assistant_channel(n)}")

    # workcrews/
    for n, r in team["lanes"].items():
        wt = Lanes.lane_wt(session, t, n, r)
        if not v55 or v55.standing_worktree(r):
            Worktrees.ensure_worktree(session, t, team, wt, branch=Lanes.lane_branch(t, n, r),
                                 start=lane_start(t, r), repo=Lanes.lane_repo(session, t, r))
        cwd = Lanes.lane_cwd(session, t, n, r)
        if r.get("workdir") and not ports.files.exists(cwd):
            sys.exit(f"lane '{n}': workdir {cwd} does not exist")
        Worktrees.make_session_folders(session, t, n)
        Provision.provision_claude(session, t, cwd, t.ledger(n) / "memory")
        Records.save_json(session, t.team_file, team)

    for name, x in t.pins.items():
        rec = team.setdefault("pins", {}).get(name)
        path = Path(rec["path"]) if rec else t.pin_path(name)
        Worktrees.ensure_worktree(session, t, team, path, branch=t.pin_branch(), start=x["ref"],
                        repo=ports.expand(Path(x['repo'])))
        team["pins"][name] = {"path": str(path), "ref": rec["ref"] if rec else x["ref"]}
        Provision.link(session, t.pin_dir(name) / "current", path)
        Output.say_line(session, f"pin {name}: {path.name} on {t.pin_branch()} (current)")

    # root_links sit beside the base checkout, for tracked links like `packages -> ../packages`,
    # and beside every other worktree codeteam makes: exchange and integration (none for a lab, a landing team or
    # under [land] v55), each lane's worktree and its requests/ (fulcrum's packages reach `../../moot-pin`, 2026-10-24).
    beside = [t.repo.parent, *(t.tier_wt(x).parent for x in init_tiers(t, v55)[1:])]
    for n, r in team["lanes"].items():
        beside += [Lanes.lane_wt(session, t, n, r).parent, Lanes.lane_wt(session, t, n, r).parent / "requests"]
    for lname, target in t.root_links.items():
        for d in dict.fromkeys(beside):
            ports.files.ensure_folder(d)
            Provision.link(session, d / lname, Path(t.expand(target)))
    for n in [*t.staff(), *team["lanes"]]:
        for lname, target in t.session_links.items():
            Provision.link(session, t.session_dir(n) / lname, Path(t.expand(target)))

    for o in t.links:
        ports.files.ensure_folder(t.link_channel(o).parent)
        ports.files.touch(t.link_channel(o))
    for a in t.assistants:
        for o in t.assistant_links(a):
            ports.files.ensure_folder(t.assistant_link_channel(a, o).parent)
            ports.files.touch(t.assistant_link_channel(a, o))

    sessions = Records.load_json(session, t.sessions_file, {})
    for n in [*t.staff(), *team["lanes"]]:
        sessions.setdefault(n, {"id": str(ports.clock.new_sid())})
    Records.save_json(session, t.sessions_file, sessions)
    Records.save_json(session, t.team_file, team)
    Roles.render_roles(session, t, team)
    Scripts.write_restart_file(session, t)
    trust_step(session, t, team)
    # HALTED (step 11) before land (10a), so a failing land verb leaves a new team halted; then herdr (manifest as
    # given: check-team reads it; in-process callers may omit it) and check-team (11)
    halt_new_team(session, t, new)
    for line in run_land_entries(session, t) + add_herdr_team(session, getattr(args, "manifest", None) or t.manifest):
        Output.say_line(session, f"still to run: {line}")
    run_check_team(ports, t)
    if new:
        print(f"Next: after one throwaway work order passes (docs/new-team.md step 11), remove {t.home / 'HALTED'}", file=session.ports.stdout())
    print(f"done. Next: {ports.checkout / 'v2' / 'bin' / 'codeteam2'} up {t.manifest}" if v55
          else f"done. Next: codeteam launch {t.manifest} all", file=session.ports.stdout())
