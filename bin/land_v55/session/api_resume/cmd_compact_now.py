from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_compact_now(t: Team, args):
    """Run by the zone guard's Stop hook once a session has written its handoff
    (/prepare-for-compact ends with "Ready. Run /compact now."): type /compact into
    its tab through type_checked, wait until the compaction lands in its transcript, then type the line
    that has it recover and carry on. A session never compacts itself, and an
    automatic compaction at 100% would cut it off with no handoff."""
    team = host.load_team(t)
    n = args.session
    e = host.load_json(host.registry_file(t), {}).get(n, {})
    tr = host.Path(args.transcript) if args.transcript else None

    def boundaries():
        try:
            return tr.read_text(errors="ignore").count('"compact_boundary"') if tr else 0
        except OSError:
            return 0
    host.time.sleep(3)          # let the turn that posted the handoff end
    before = boundaries()
    if not host.type_checked(t, team, n, e, "/compact", stop=False):
        host.say_line(f"{n}: compact-now could not type into its tab")
        return
    host.say_line(f"{n}: /compact after its handoff")
    end = host.time.time() + 1200
    while host.time.time() < end:
        host.time.sleep(10)
        if boundaries() > before:
            break
    else:
        host.say_line(f"{n}: no compaction seen in 20 min; resume line not typed")
        return
    host.time.sleep(5)
    if host.type_checked(t, team, n, e, "Compaction done. Do steps 1-3 of .claude/commands/recover-from-compact.md, "
                         f"then carry on with your work: run `{t.cmd('watch')} {n} --now` and do what it prints.",
                         stop=False):
        host.say_line(f"{n}: resumed after /compact")
