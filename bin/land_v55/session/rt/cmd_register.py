host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def cmd_register(args):
    """Record the session's pid with its start time. A failed start-time probe logs "owner probe failed",
    writes nothing and returns 1."""
    try:
        birth = host.proc_start(args.pid)
    except RuntimeError as ex:
        host.log(f"{args.name}: owner probe failed: {ex}")
        return 1
    with host.registry(args) as reg:
        e = reg["sessions"].setdefault(args.name, {})
        e.update(
            state="awake", pid=args.pid, birth=birth, cwd=host.os.path.realpath(args.cwd), mail=host.os.path.realpath(args.mail),
            target=args.target, launch=args.launch, launched_at=host.now(), pending_exit=None,
            compact_try=None, compact_fail=e.get("compact_fail", 0),
        )
        for k in ("swt", "transcript", "match"):
            v = getattr(args, k)
            if v:
                e[k] = host.os.path.realpath(v) if k != "match" else v
    for d in host.mail_dirs(args.mail):
        d.mkdir(parents=True, exist_ok=True)
    host.log(f"{args.name}: registered pid {args.pid}")
    return 0
