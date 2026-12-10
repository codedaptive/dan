from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_procreg(t: Team, args):
    """Run by the launch script: record the PID of its claude child and that process's start time. A failed
    start-time probe exits non-zero with "owner probe failed" and records nothing."""
    rt = host._rt()
    child = None
    for _ in range(20):
        r = host.subprocess.run(["pgrep", "-P", str(args.parent)], capture_output=True, text=True)
        for pid in r.stdout.split():
            if "claude" in rt.proc_command(int(pid)):
                child = int(pid)
        if child:
            break
        host.time.sleep(1)
    try:
        birth = rt.proc_start(child) if child else None
    except RuntimeError as ex:
        host.sys.exit(f"{args.name}: owner probe failed: {ex}")
    if not birth:
        host.sys.exit(f"{args.name}: no claude child of {args.parent}")
    team = host.load_team(t)
    cwd = host.launch_target(t, team, args.name)[0]
    sid = host.load_json(t.sessions_file, {}).get(args.name, {}).get("id", "")
    with host.registry_txn(t) as reg:
        reg[args.name] = {"state": "awake", "pid": child, "birth": birth, "cwd": host.os.path.realpath(cwd),
                          "launched_at": host.time.time(), "sid": sid,
                          "transcript": str(host.transcript_of(host.os.path.realpath(cwd), sid))}
    host.say_line(f"{args.name}: pid {child}")
