from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_watch(t: Team, args):
    """Wait until a message for this session lands in its inbox, print the
    messages addressed to it, and exit. Run it in the background and again after
    each wake. Waiting costs nothing: no tokens until it prints.

    The background watch shows a message once and leaves it unread (CW1): the
    role text then runs `watch --now`, which prints everything waiting and files
    it as read. Messages already shown are remembered in the inbox's .notified,
    so a re-armed watch does not wake again on them.

    A session wakes for messages addressed to it by name, and for anything on
    its own channel addressed to it. Other messages it receives (General lines
    for all, status chatter) wait and print with its next wake. --also TEXT also
    wakes it on a General line containing TEXT."""
    team = host.load_team(t)
    n = args.name
    if n != "orc" and n not in team["lanes"] and n not in t.assistants:
        host.sys.exit(f"unknown session '{n}'")
    box = t.inbox(n)
    read = box / "read"
    mine = host.own_names(t, n)
    seen_f = box / ".notified"
    def seen():
        try:
            return set(seen_f.read_text().split())
        except OSError:
            return set()
    gstart = len(t.general.read_text(errors="ignore").splitlines()) if args.also and t.general.exists() else 0
    end = host.time.time() + args.timeout
    owner = None if args.now else host._owning_session()
    if str(host.TOOL_DIR / "share") not in host.sys.path:
        host.sys.path.insert(0, str(host.TOOL_DIR / "share"))
    from codeteam_pid_alive import pid_alive
    while True:
        if owner and not pid_alive(owner):
            return          # its session is gone (sleep, kill, crash): an orphan watch helps nobody
        items, wake = [], False
        shown = seen() if not args.now else set()
        for f in sorted(box.glob("*.json")) if box.exists() else []:
            try:
                m = host.json.loads(f.read_text())
            except (OSError, ValueError):
                continue
            items.append((f, m))
            if mine & {x.strip() for x in m.get("to", "").split(",")} and f.name not in shown:
                wake = True
        hits = []
        if args.also and t.general.exists():
            hits = [x for x in t.general.read_text(errors="ignore").splitlines()[gstart:]
                    if any(a in x for a in args.also)]
            wake = wake or bool(hits)
        if args.now and not (items or hits):
            print("nothing waiting")
            return
        if wake and not args.now:
            # Show the new ones and leave everything unread for `watch --now`.
            new = [(f, m) for f, m in items if mine & {x.strip() for x in m.get("to", "").split(",")} and f.name not in shown]
            for f, m in new:
                print(f"{m['chan']}: {m['time']} | {m['from']} | {m['type']} {m['to']} | {m['text']}")
            with seen_f.open("a") as fh:
                fh.write("".join(f.name + "\n" for f, _ in new))
            for x in hits:
                print(f"general: {x}")
            print(f"(left unread: run `{t.cmd('watch')} {n} --now` to take them)")
            return
        if args.now:
            # Only messages addressed to this session reach its context.
            # Broadcasts and status chatter are filed as read; the channel
            # logs keep them.
            read.mkdir(parents=True, exist_ok=True)
            other = 0
            for f, m in items:
                if mine & {x.strip() for x in m.get("to", "").split(",")}:
                    print(f"{m['chan']}: {m['time']} | {m['from']} | {m['type']} {m['to']} | {m['text']}")
                else:
                    other += 1
                f.rename(read / f.name)
            left = seen() - {f.name for f, _ in items}
            try:
                seen_f.write_text("".join(x + "\n" for x in sorted(left)))
            except OSError:
                pass
            if other and not hits and not any(mine & {x.strip() for x in m.get("to", "").split(",")} for _, m in items):
                print("nothing for you")
            for x in hits:
                print(f"general: {x}")
            return
        if args.timeout and host.time.time() >= end:
            print(f"nothing for you in {args.timeout // 60} minutes; run watch again")
            return
        host.time.sleep(3)
