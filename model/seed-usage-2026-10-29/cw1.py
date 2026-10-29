from pathlib import Path
p=Path("/Users/bob/devlop/codeteam/bin/codeteam"); s=p.read_text()
def sub(o,n):
    global s; assert s.count(o)==1,o[:70]; s=s.replace(o,n)
sub('''    """Wait until a message for this session lands in its inbox, print the
    messages addressed to it, file everything waiting as read, and exit. Run it in the background and
    again after each wake. Waiting costs nothing: no tokens until it prints.''','''    """Wait until a message for this session lands in its inbox, print the
    messages addressed to it, and exit. Run it in the background and again after
    each wake. Waiting costs nothing: no tokens until it prints.

    The background watch shows a message once and leaves it unread (CW1): the
    role text then runs `watch --now`, which prints everything waiting and files
    it as read. Messages already shown are remembered in the inbox's .notified,
    so a re-armed watch does not wake again on them.''')
sub('''    box = t.inbox(n)
    read = box / "read"
    mine = own_names(t, n)''','''    box = t.inbox(n)
    read = box / "read"
    mine = own_names(t, n)
    seen_f = box / ".notified"
    def seen():
        try:
            return set(seen_f.read_text().split())
        except OSError:
            return set()''')
sub('''        items, wake = [], False
        for f in sorted(box.glob("*.json")) if box.exists() else []:
            try:
                m = json.loads(f.read_text())
            except (OSError, ValueError):
                continue
            items.append((f, m))
            if mine & {x.strip() for x in m.get("to", "").split(",")}:
                wake = True''','''        items, wake = [], False
        shown = seen() if not args.now else set()
        for f in sorted(box.glob("*.json")) if box.exists() else []:
            try:
                m = json.loads(f.read_text())
            except (OSError, ValueError):
                continue
            items.append((f, m))
            if mine & {x.strip() for x in m.get("to", "").split(",")} and f.name not in shown:
                wake = True''')
sub('''        if wake or args.now:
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
                f.rename(read / f.name)''','''        if wake and not args.now:
            # Show the new ones and leave everything unread for `watch --now`.
            new = [(f, m) for f, m in items if mine & {x.strip() for x in m.get("to", "").split(",")} and f.name not in shown]
            for f, m in new:
                print(f"{m['chan']}: {m['time']} | {m['from']} | {m['type']} {m['to']} | {m['text']}")
            with seen_f.open("a") as fh:
                fh.write("".join(f.name + "\\n" for f, _ in new))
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
                seen_f.write_text("".join(x + "\\n" for x in sorted(left)))
            except OSError:
                pass''')
p.write_text(s); print("ok")
