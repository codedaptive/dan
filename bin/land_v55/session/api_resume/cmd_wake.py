from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_wake(t: Team, args):
    """Cron, each minute. An asleep session with a message waiting: make warm
    in its worktree, then a fresh launch. A HALTED file beside the registry
    keeps the whole team down: mail waits in the inboxes until it is removed."""
    halted = host.registry_file(t).parent / "HALTED"
    if halted.exists():
        return
    # One wake at a time. Launches are paced, so a run can outlast the minute;
    # a second wake reading the registry meanwhile saw lanes the first had not
    # reached yet as asleep and launched them again (2026-10-20: QueueKit x3,
    # SubstrateTypes x2), and its stale save erased the pids launch recorded.
    lock = host.cron_lock(t, wait=False)
    if lock is None:
        return
    team = host.load_team(t)
    host.settle_launching(t, team)
    host.resume_api_stalled(t, team, host.load_json(host.registry_file(t), {}), dry_run=getattr(args, "plan", False))
    # A cap on lanes awake at once: 40 lanes waking together drove the load average
    # to 270 (2026-10-22). team/max-awake-lanes (a number) overrides max_awake_lanes
    # in the manifest; none means no cap. Staff are never capped.
    cap = t.m.get("max_awake_lanes")
    capf = host.registry_file(t).parent / "max-awake-lanes"
    if capf.exists():
        try:
            cap = int(capf.read_text().split()[0])
        except (ValueError, IndexError):
            pass
    # First come, first served: the lane whose oldest message has waited longest goes
    # first (it was alphabetical). At the cap, the done lane quiet longest is put to
    # sleep to make room; a lane with a lead, queued work or mail is never moved.
    now = host.time.time()
    order = []
    for n in host.load_json(host.registry_file(t), {}):
        w = host.oldest_waiting(t, n)
        if w is not None:
            order.append((w, n))
    plan = getattr(args, "plan", False)
    for _, n in sorted(order):
        # Fresh read per lane: launch writes the registry.
        reg = host.load_json(host.registry_file(t), {})
        e = reg.get(n, {})
        if e.get("state") != "asleep" or not t.managed(n) or not host.waiting_files(t, n):
            continue
        # team/held/<name>: Bob keeps this session asleep (quota); its mail waits.
        if (host.registry_file(t).parent / "held" / n).exists():
            if plan:
                print(f"held {n}: team/held/{n}")
            continue
        if cap is not None and n in team["lanes"]:
            awake = sum(1 for k, x in reg.items() if k in team["lanes"] and
                        (x.get("state") == "launching" or (x.get("state") == "awake" and host._rt().alive(x.get("pid")))))
            if awake >= int(cap):
                done = sorted(((q, k) for k, x in reg.items()
                               if (q := host.done_quiet_min(t, team, k, x, now)) is not None), reverse=True)
                if not done:
                    if plan:
                        print(f"wait {n}: cap {cap} full, no lane done")
                    continue
                if plan:
                    print(f"swap: sleep {done[0][1]} (done, quiet {done[0][0]:.0f} min), wake {n}")
                    continue
                if not host.swap_out(t, team, done[0][1], now):
                    continue
                host.say_line(f"{n}: woken in the slot of {done[0][1]} (lane cap {cap})")
        if plan:
            print(f"wake {n}")
            continue
        cwd = host.launch_target(t, team, n)[0]
        if n in team["lanes"]:
            r = host.subprocess.run(["make", "warm"], cwd=cwd, capture_output=True, text=True)
            host.say_line(f"{n}: make warm exit {r.returncode}")
        with host.registry_txn(t) as reg:
            if reg.get(n, {}).get("state") != "asleep":
                continue
            reg[n].update(state="launching", launching_since=host.time.time())
        host.subprocess.run(f"{t.cmd('launch')} {n}", shell=True)
