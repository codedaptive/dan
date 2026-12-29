from __future__ import annotations

from dan.manifest.harness_of import harness_of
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
from dan.manifest.install_record import install_record

import sys
from datetime import datetime
from pathlib import Path

from dan.runtime.git import (
    git,
    head_branch,
)
from dan.runtime.init.carry_team_handoffs import carry_team_handoffs
from dan.runtime.init.checks import hand_step_missing
from dan.runtime.init.codex_approval import codex_approval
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
from dan.runtime.init.regenerate_launch import regenerate_launch
from dan.runtime.init.write_login_agents import write_login_agents


def cmd_init(session: Session, t, args):
    ports = session.ports
    git(ports, t.repo, "rev-parse", "--git-dir")
    plan = Worktrees.v55_provision(session, t)
    if head_branch(ports, t.repo) != t.base and not (plan and detached_on_base(ports, t)):
        sys.exit(f"{t.repo} must be the checkout of {t.base}{', on it or detached at its tip' if plan else ''}; it is on "
                 f"'{head_branch(ports, t.repo) or 'no branch'}'")
    Packages.refuse_unowned_packages(session, t)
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
            names = []
        elif not names:
            print(f"Discovered {len(found)} lanes: {', '.join(found)}", file=session.ports.stdout())
            sys.exit("Choose lanes with --lanes A,B, a 'pilot' list in the manifest, or --all-lanes.")
        unknown = [n for n in names if n not in found]
        if unknown:
            sys.exit(f"unknown lanes: {', '.join(unknown)}\nknown: {', '.join(found)}")
        chosen = {n: found[n] for n in names}

    needed: dict[str, list[str]] = {}
    for n in ["orc", *t.assistants, *(team["lanes"] | chosen)]:
        harness = harness_of(t.m, n)
        if harness != "claude" and t.managed(n):
            needed.setdefault(harness, []).append(n)
    if needed:
        approved = install_record(files=ports.files)["harness"]
        refused = [f"init needs the installer's {harness} approval for: {', '.join(seats)}"
                   for harness, seats in needed.items() if not approved.get(harness, False)]
        if refused:
            sys.exit("\n".join(refused))

    print(f"codeteam init {t.product} ({'v5.5' if plan else t.mode}): repo {t.repo_name}, base {base_ref}", file=session.ports.stdout())
    print(f"  lanes ({len(chosen)}): {', '.join(chosen)}", file=session.ports.stdout())
    print(f"  assistants: {', '.join(t.assistants) or 'none'}; links: {', '.join(t.links) or 'none'}", file=session.ports.stdout())
    print(f"  team folder: {t.root}", file=session.ports.stdout())
    new = not ports.files.exists(t.sessions_file)
    stop = hand_step_missing(ports, t)
    if args.dry_run:
        for path, branch in init_worktrees(session, t, team, chosen, plan):
            print(f"  would create worktree {path} on {branch}", file=session.ports.stdout())
        for line in init_plan(session, t, new):
            print(line, file=session.ports.stdout())
        if stop:
            print(f"  would stop: {stop}", file=session.ports.stdout())
        print("  dry run: nothing changed", file=session.ports.stdout())
        return
    if stop:
        sys.exit(f"init stops at a hand step:\n  {stop}")
    if plan and head_branch(ports, t.repo) == t.base:
        git(ports, t.repo, "switch", "--detach", t.base)
    add_docs_seat(ports, t, new)

    for sub in ("roles", "launch"):
        ports.files.ensure_folder(t.home / sub)
    ports.files.touch(t.general)
    install_catalog(session, t)
    Bundle.seed_claude_home(session, t)
    team["lanes"].update(chosen)
    team["updated"] = datetime.fromtimestamp(ports.clock.now()).isoformat(timespec="seconds")
    Records.save_json(session, t.team_file, team)

    if plan:
        plan.branch_line(team)
    elif not t.lab:
        Worktrees.ensure_branch(session, t, team, t.integration, t.base)
        Worktrees.ensure_branch(session, t, team, t.exchange, t.integration)
        for tier in init_tiers(t, plan)[1:]:
            Worktrees.ensure_worktree(session, t, team, t.tier_wt(tier), branch=t.tier_branch(tier))

    for tier in init_tiers(t, plan):
        Provision.provision_claude(session, t, t.tier_wt(tier), t.tier_dir(tier) / "agent-memory")
    for n in t.staff():
        Worktrees.make_session_folders(session, t, n, channel=(n != "orc"))
    make_designer_home(session, t)
    for n in t.assistants:
        if not t.managed(n):
            if not ports.files.exists(t.assistant_home(n)):
                Output.warn(session, f"assistant {n}: {t.assistant_home(n)} does not exist")
            ports.files.touch(t.assistant_channel(n))
            Output.say_line(session, f"assistant {n}: external; channel {t.assistant_channel(n)}")

    for n, r in team["lanes"].items():
        wt = Lanes.lane_wt(session, t, n, r)
        if not plan or plan.standing_worktree(r):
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

    beside = [t.repo.parent, *(t.tier_wt(x).parent for x in init_tiers(t, plan)[1:])]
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
    regenerate_launch(session, t, team, sessions)
    carry_team_handoffs(session, t, team["lanes"], session.handoff_readable)
    Roles.render_roles(session, t, team)
    Scripts.write_restart_file(session, t)
    trust_step(session, t, team)
    halt_new_team(session, t, new)
    codex_approval(session, t, team)
    for line in run_land_entries(session, t) + add_herdr_team(session, getattr(args, "manifest", None) or t.manifest):
        Output.say_line(session, f"still to run: {line}")
    for path in write_login_agents(ports, t.manifest):
        Output.say_line(session, f"login agent: wrote {path}")
    run_check_team(ports, t)
    if new:
        print(f"Next: after one throwaway work order passes (docs/new-team.md step 11), remove {t.home / 'HALTED'}", file=session.ports.stdout())
    print(f"done. Next: {ports.checkout / 'v2' / 'bin' / 'codeteam2'} up {t.manifest}" if plan
          else f"done. Next: codeteam launch {t.manifest} all", file=session.ports.stdout())
