from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_init(t: Team, args):
    host.git(t.repo, "rev-parse", "--git-dir")
    v55 = host.v55_provision(t)     # [land] v55's checkout plan (bin/land_v55/session/); else None
    # G8 leaves a v5.5 live checkout detached at the base (git checkout --detach), which init accepts too.
    if host.head_branch(t.repo) != t.base and not (v55 and host.detached_on_base(t)):
        host.sys.exit(f"{t.repo} must be the checkout of {t.base}; it is on "
                 f"'{host.head_branch(t.repo) or 'no branch'}'")
    host.refuse_unowned_packages(t)     # a code package under no lane refuses init, --dry-run too, before any write
    if t.repo != t.design_wt_expected():
        host.warn(f"the base checkout is {t.repo}; the layout puts it at {t.design_wt_expected()}")
    team = host.load_json(t.team_file, {"product": t.product, "lanes": {}})
    base_ref = t.base
    found = host.discover_lanes(t, base_ref)
    if args.all_lanes:
        chosen = found
    else:
        names = [x.strip() for x in args.lanes.split(",")] if args.lanes else t.pilot
        if not names and not found:
            names = []          # a team with no lanes yet (its designer works them out)
        elif not names:
            print(f"Discovered {len(found)} lanes: {', '.join(found)}")
            host.sys.exit("Choose lanes with --lanes A,B, a 'pilot' list in the manifest, or --all-lanes.")
        unknown = [n for n in names if n not in found]
        if unknown:
            host.sys.exit(f"unknown lanes: {', '.join(unknown)}\nknown: {', '.join(found)}")
        chosen = {n: found[n] for n in names}

    print(f"codeteam init {t.product} ({'v5.5' if v55 else t.mode}): repo {t.repo_name}, base {base_ref}")
    print(f"  lanes ({len(chosen)}): {', '.join(chosen)}")
    print(f"  assistants: {', '.join(t.assistants) or 'none'}; links: {', '.join(t.links) or 'none'}")
    print(f"  team folder: {t.root}")
    new = not t.sessions_file.exists()     # a new team has no sessions file yet; read before anything is written
    stop = host.hand_step_missing(t)        # steps 1, 2 and 9 (new-team.md): done by hand, checked before any write
    if args.dry_run:
        for path, branch in host.init_worktrees(t, team, chosen, v55):
            print(f"  would create worktree {path} on {branch}")
        for line in host.init_plan(t, new):
            print(line)
        if stop:
            print(f"  would stop: {stop}")
        print("  dry run: nothing changed")
        return
    if stop:
        host.sys.exit(f"init stops at a hand step:\n  {stop}")
    host.add_docs_seat(t, new)

    for sub in ("roles", "launch"):
        (t.home / sub).mkdir(parents=True, exist_ok=True)
    t.general.touch()
    host.install_catalog(t)     # step 8: the agents, from the generator or the bundle
    host.seed_claude_home(t)
    team["lanes"].update(chosen)
    team["updated"] = host.datetime.now().isoformat(timespec="seconds")
    host.save_json(t.team_file, team)

    # The branch line: base -> integration -> exchange (factory only), with a checkout of each for a factory team that
    # does not land with codeteam-land (init_tiers: a v5.4 landing team keeps the branches but has no checkouts).
    if v55:
        v55.branch_line(team)
    elif not t.lab:
        host.ensure_branch(t, team, t.integration, t.base)
        host.ensure_branch(t, team, t.exchange, t.integration)
        for tier in host.init_tiers(t, v55)[1:]:
            host.ensure_worktree(t, team, t.tier_wt(tier), branch=t.tier_branch(tier))
        host.backup(t, t.integration, t.exchange)

    # Tiers with a checkout (init_tiers: design only for a lab, a landing team or under [land] v55); each staff
    # session gets its records folder there.
    for tier in host.init_tiers(t, v55):
        host.provision_claude(t, t.tier_wt(tier), t.tier_dir(tier) / "agent-memory")
    for n in t.staff():
        host.make_session_folders(t, n, channel=(n != "orc"))     # the orchestrator's channel is general.log
    host.make_designer_home(t)      # step 10: a designer from day one
    for n in t.assistants:
        if not t.managed(n):
            if not t.assistant_home(n).exists():
                host.warn(f"assistant {n}: {t.assistant_home(n)} does not exist")
            t.assistant_channel(n).touch()
            host.say_line(f"assistant {n}: external; channel {t.assistant_channel(n)}")

    # workcrews/
    for n, r in team["lanes"].items():
        wt = host.lane_wt(t, n, r)
        if not v55 or v55.standing_worktree(r):
            host.ensure_worktree(t, team, wt, branch=host.lane_branch(t, n, r),
                                 start=host.lane_start(t, r), repo=host.lane_repo(t, r))
        cwd = host.lane_cwd(t, n, r)
        if r.get("workdir") and not cwd.exists():
            host.sys.exit(f"lane '{n}': workdir {cwd} does not exist")
        host.make_session_folders(t, n)
        host.provision_claude(t, cwd, t.ledger(n) / "memory")
        host.save_json(t.team_file, team)

    for name, x in t.pins.items():
        rec = team.setdefault("pins", {}).get(name)
        path = host.Path(rec["path"]) if rec else t.pin_path(name)
        host.ensure_worktree(t, team, path, branch=t.pin_branch(), start=x["ref"],
                        repo=host.Path(x["repo"]).expanduser())
        team["pins"][name] = {"path": str(path), "ref": rec["ref"] if rec else x["ref"]}
        host.link(t.pin_dir(name) / "current", path)
        host.say_line(f"pin {name}: {path.name} on {t.pin_branch()} (current)")

    # root_links sit beside the base checkout, for tracked links like `packages -> ../packages`,
    # and beside every other worktree codeteam makes: exchange and integration (none for a lab, a landing team or
    # under [land] v55), each lane's worktree and its requests/ (fulcrum's packages reach `../../moot-pin`, 2026-10-24).
    beside = [t.repo.parent, *(t.tier_wt(x).parent for x in host.init_tiers(t, v55)[1:])]
    for n, r in team["lanes"].items():
        beside += [host.lane_wt(t, n, r).parent, host.lane_wt(t, n, r).parent / "requests"]
    for lname, target in t.root_links.items():
        for d in dict.fromkeys(beside):
            d.mkdir(parents=True, exist_ok=True)
            host.link(d / lname, host.Path(t.expand(target)))
    for n in [*t.staff(), *team["lanes"]]:
        for lname, target in t.session_links.items():
            host.link(t.session_dir(n) / lname, host.Path(t.expand(target)))

    for o in t.links:
        t.link_channel(o).parent.mkdir(parents=True, exist_ok=True)
        t.link_channel(o).touch()
    for a in t.assistants:
        for o in t.assistant_links(a):
            t.assistant_link_channel(a, o).parent.mkdir(parents=True, exist_ok=True)
            t.assistant_link_channel(a, o).touch()

    sessions = host.load_json(t.sessions_file, {})
    for n in [*t.staff(), *team["lanes"]]:
        sessions.setdefault(n, {"id": str(host.uuid.uuid4())})
    host.save_json(t.sessions_file, sessions)
    host.save_json(t.team_file, team)
    host.render_roles(t, team)
    host.write_restart_file(t)
    host.trust_step(t, team)
    # HALTED (step 11) before land (10a), so a failing land verb leaves a new team halted; then herdr (manifest as
    # given: check-team reads it; in-process callers may omit it) and check-team (11)
    host.halt_new_team(t, new)
    for line in host.run_land_entries(t) + host.add_herdr_team(getattr(args, "manifest", None) or t.manifest):
        host.say_line(f"still to run: {line}")
    host.run_check_team(t)
    if new:
        print(f"Next: after one throwaway work order passes (docs/new-team.md step 11), remove {t.home / 'HALTED'}")
    print(f"done. Next: {host.TOOL_DIR / 'v2' / 'bin' / 'codeteam2'} up {t.manifest}" if v55
          else f"done. Next: codeteam launch {t.manifest} all")
