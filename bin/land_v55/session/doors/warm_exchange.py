from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


# ---- lanes
def warm_exchange(t, lane):
    """After a zone's work lands on exchange, build that zone there in the background
    (BUILD-REBUILD 2.3, 2026-10-23): `make warm-build` compiles its tests through the caches
    in the exchange worktree, so the Swift compile cache holds the newest exchange code and
    exchange's cargo-target (the folder new worktrees copy) is current before any zone needs
    them. Mechanical, no agent; output in <team>/warm-exchange.log. Never blocks the push."""
    team = host.load_team(t)
    zone = team["lanes"].get(lane, {}).get("path", "")
    if not zone or zone == "." or str(t.env.get("MOOT_SWIFT_XCODE", "")) != "1":
        return
    ex = t.ex_wt()
    if not host.Path(ex).is_dir():
        return
    env = dict(host.os.environ, **{k: t.expand(v) for k, v in t.env.items()}, CODETEAM_ZONE=zone,
               MAKEFILES=str(host.TOOL_DIR / "zone" / "zone.mk"), CODETEAM_HOME=str(host.TOOL_DIR))
    log = open(t.home / "warm-exchange.log", "a")
    log.write(f"\n== {host.time.strftime('%Y-%m-%d %H:%M:%S')} {lane} ({zone})\n"); log.flush()
    host.subprocess.Popen(["nice", "-n", "10", "make", "--no-print-directory", "warm-build"], cwd=ex, env=env,
                     stdout=log, stderr=host.subprocess.STDOUT, stdin=host.subprocess.DEVNULL, start_new_session=True)
    host.say_line(f"{lane}: warming exchange ({zone}) in the background")
