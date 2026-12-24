from __future__ import annotations

import json
import sys

from dan.manifest.seat_display import seat_display

from .resources import Resources
from .team import Team


class Watch(Resources):
    def _owning_session(self):
        """The Claude Code process this watch runs under (nearest ancestor), or None."""
        pid = self.ports.parent_pid()
        for _ in range(8):
            r = self.ports.run(
                ["ps", "-o", "ppid=,command=", "-p", str(pid)], capture_output=True, text=True
            ).stdout.strip()
            if not r:
                return None
            ppid, _, cmd = r.partition(" ")
            if "/.local/bin/claude" in cmd or cmd.strip().endswith("/claude") or " claude " in f" {cmd} ":
                return pid
            if not ppid.strip().isdigit() or int(ppid) <= 1:
                return None
            pid = int(ppid)
        return None

    @staticmethod
    def addressed_to(line, names) -> bool:
        """True when a channel line's TO field names one of `names`.
        Line format: `date | from | TYPE to[,to...] | text`."""
        parts = [x.strip() for x in line.split("|")]
        if len(parts) < 3:
            return False
        head = parts[2].split(None, 1)
        return len(head) == 2 and bool(names & {x.strip() for x in head[1].split(",")})

    def cmd_roles(self, t: Team, args):
        """Re-render every session's role file from the templates. Sessions read
        the new text at their next start or when told to re-read it. Also provisions eligible existing
        folders' .claude and creates missing managed assistants' v5 session folders (relink_claude)."""
        self.render_roles(t, self.load_team(t))

    def cmd_rotate(self, t: Team, args):
        """Like syslog: read messages older than --hours (default 24) go into a
        .tgz in each inbox's archive/ folder. Run hourly from cron."""

        team = self.load_team(t)
        names = [*t.staff(), *team["lanes"], *[a for a in t.assistants if not t.managed(a)]]
        cutoff = self.ports.clock.now() - args.hours * 3600
        total = 0
        for k in names:
            rd = t.inbox(k) / "read"
            old = (
                [f for f in self.ports.files.glob(rd, "*.json") if self.ports.files.info(f).mtime < cutoff]
                if self.ports.files.exists(rd)
                else []
            )
            if not old:
                continue
            arc = t.inbox(k) / "archive"
            self.ports.files.ensure_folder(arc)
            tgz = arc / f"read-{self.local_now():%Y%m%d-%H%M%S}.tgz"
            self.ports.archive(tgz, old)
            for f in old:
                self.ports.files.remove(f)
            total += len(old)
        print(f"{t.product}: archived {total} read messages", file=self.ports.stdout())

    def cmd_watch(self, t: Team, args):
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
        team = self.load_team(t)
        n = args.name
        if n != "orc" and n not in team["lanes"] and n not in t.assistants:
            sys.exit(f"unknown session '{n}'")
        box = t.inbox(n)
        read = box / "read"
        mine = self.own_names(t, n)
        seen_f = box / ".notified"

        def seen():
            try:
                return set(self.ports.files.read_text(seen_f).split())
            except OSError:
                return set()

        gstart = (
            len(self.ports.files.read_text(t.general, errors="ignore").splitlines())
            if args.also and self.ports.files.exists(t.general)
            else 0
        )
        end = self.ports.clock.now() + args.timeout
        owner = None if args.now else self._owning_session()

        pid_alive = self.ports.proc.pid_alive
        while True:
            if owner and not pid_alive(owner):
                return  # its session is gone (sleep, kill, crash): an orphan watch helps nobody
            items, wake = [], False
            shown = seen() if not args.now else set()
            for f in sorted(self.ports.files.glob(box, "*.json")) if self.ports.files.exists(box) else []:
                try:
                    m = json.loads(self.ports.files.read_text(f))
                except (OSError, ValueError):
                    continue
                items.append((f, m))
                if mine & {x.strip() for x in m.get("to", "").split(",")} and f.name not in shown:
                    wake = True
            hits = []
            if args.also and self.ports.files.exists(t.general):
                hits = [
                    x
                    for x in self.ports.files.read_text(t.general, errors="ignore").splitlines()[gstart:]
                    if any(a in x for a in args.also)
                ]
                wake = wake or bool(hits)
            if args.now and not (items or hits):
                print("nothing waiting", file=self.ports.stdout())
                return
            if wake and not args.now:
                # Show the new ones and leave everything unread for `watch --now`.
                new = [
                    (f, m)
                    for f, m in items
                    if mine & {x.strip() for x in m.get("to", "").split(",")} and f.name not in shown
                ]
                for f, m in new:
                    print(
                        f"{m['chan']}: {m['time']} | {m['from']} | {m['type']} {m['to']} | {m['text']}",
                        file=self.ports.stdout(),
                    )
                self.ports.files.append(seen_f, "".join(f.name + "\n" for f, _ in new))
                for x in hits:
                    print(f"general: {x}", file=self.ports.stdout())
                print(f"(left unread: run `{t.cmd('watch')} {n} --now` to take them)", file=self.ports.stdout())
                return
            if args.now:
                # Only messages addressed to this session reach its context.
                # Broadcasts and status chatter are filed as read; the channel
                # logs keep them.
                self.ports.files.ensure_folder(read)
                other = 0
                for f, m in items:
                    if mine & {x.strip() for x in m.get("to", "").split(",")}:
                        print(
                            f"{m['chan']}: {m['time']} | {m['from']} | {m['type']} {m['to']} | {m['text']}",
                            file=self.ports.stdout(),
                        )
                    else:
                        other += 1
                    self.ports.files.move_atomic(f, read / f.name)
                left = seen() - {f.name for f, _ in items}
                try:
                    self.ports.files.write_text(seen_f, "".join(x + "\n" for x in sorted(left)))
                except OSError:
                    pass
                if (
                    other
                    and not hits
                    and not any(mine & {x.strip() for x in m.get("to", "").split(",")} for _, m in items)
                ):
                    print("nothing for you", file=self.ports.stdout())
                for x in hits:
                    print(f"general: {x}", file=self.ports.stdout())
                return
            if args.timeout and self.ports.clock.now() >= end:
                print(f"nothing for you in {args.timeout // 60} minutes; run watch again", file=self.ports.stdout())
                return
            self.ports.clock.sleep(3)

    def own_names(self, t, name):
        if name == "orc":
            return {t.orc_name(), "orc"}
        return {name, seat_display(t.m, name, (name,))}

    def watch_channels(self, t, team, name):
        if name == "orc":
            chans = [
                t.general,
                *[t.lane_channel(n) for n in team["lanes"]],
                *[t.assistant_channel(a) for a in t.assistants],
                *[t.link_channel(o) for o in t.links],
            ]
        elif name in t.assistants:
            chans = [
                t.assistant_channel(name),
                t.general,
                *[t.assistant_link_channel(name, o) for o in t.assistant_links(name)],
            ]
        else:
            chans = [t.lane_channel(name), t.general]
        return [c for c in chans if self.ports.files.exists(c)]
