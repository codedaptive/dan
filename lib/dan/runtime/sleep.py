from __future__ import annotations

import json
import sys

from dan.runtime.doors.checks import check_feature
from dan.runtime.git import _git_env
from dan.manifest.seat_display import seat_display

from .resources import Resources
from .team import Team


class Sleep(Resources):
    @staticmethod
    def await_file(t, lane):
        return t.ledger(lane) / "awaits.txt"

    def awaited(self, t: Team, n: str) -> set[str]:
        """Read features recorded by cmd_await and cleared by tell_waiting_lanes; missing or unreadable means none."""
        try:
            return set(self.ports.files.read_text(self.await_file(t, n)).split())
        except OSError:
            return set()

    def cmd_await(self, t: Team, args):
        """Record that a lane waits for a feature; push-up of that feature sends
        the lane a NOTE, and the nudge wakes it."""
        team = self.load_team(t)
        if args.lane not in team["lanes"]:
            sys.exit(f"unknown lane '{args.lane}'")
        f = check_feature(args.feature)
        p = self.await_file(t, args.lane)
        have = set(self.ports.files.read_text(p).split()) if self.ports.files.exists(p) else set()
        have.add(f)
        self.ports.files.ensure_folder(p.parent)
        self.ports.files.write_text(p, "\n".join(sorted(have)) + "\n")
        print(f"{args.lane} waits for feature {f}; you are told when it is pushed", file=self.ports.stdout())

    @staticmethod
    def cmd_nudge(t: Team, args):
        """Retired: does nothing and types nothing, because a typed line lands in the user's own
        typing. Sessions read mail through their own watcher."""
        return

    def cmd_sleep(self, t: Team, args):
        """Clean a session's worktree, then stop the session. It goes dark;
        `launch` resumes it later where it left off."""
        team = self.load_team(t)
        sessions = self.load_json(t.sessions_file, {})
        n = args.name
        if n != "orc" and n not in team["lanes"] and n not in t.assistants:
            sys.exit(f"unknown session '{n}'")
        if not t.managed(n):
            sys.exit(f"{n} is external; codeteam leaves its session alone")
        sid = sessions.get(n, {}).get("id", "")
        held = self.waiting_for(t, n)
        if held and not args.force:
            first = held[0]
            sys.exit(
                f"{n} has {len(held)} message(s) waiting, first from {first.get('from')} "
                f"({first.get('type')}): not sleeping. Read them with "
                f"`{t.cmd('watch')} {n} --now`. (--force sleeps anyway.)"
            )
        if n in team["lanes"] and t.sleep_clean and not team["lanes"][n].get("ref"):
            wt = self.lane_wt(t, n, team["lanes"][n])
            r = self.ports.run(t.sleep_clean, shell=True, cwd=wt, capture_output=True, text=True, env=_git_env(self.ports))
            self.say_line(
                f"{n}: `{t.sleep_clean}` "
                + ("done" if r.returncode == 0 else f"failed ({r.returncode}): {(r.stderr or r.stdout).strip()[-300:]}")
            )
        e = self.load_json(self.registry_file(t), {}).get(n)
        if e and e.get("pid") and self._rt().alive(e["pid"]):
            with self.registry_txn(t) as reg:
                gone = self._rt().precise_kill(n, reg[n])
                if gone:
                    reg[n].update(
                        state="asleep", pid=None, birth=None, asleep_since=self.ports.clock.now(), slept_by="sleep"
                    )
            self.say_line(f"{n}: dark" if gone else f"{n}: STILL RUNNING (see registry)")
        elif sid and self.session_live(sid):
            self.say_line(f"{n}: running but not in the registry; stop it by hand (no pattern kill)")
        elif self.ports.env.get("CODETEAM_SESSION") == n:
            # A lane in auto mode cannot see its own process, so it cannot stop
            # itself. Its build output is cleaned; the orchestrator stops it.
            ch = (
                t.lane_channel(n)
                if n in team["lanes"]
                else (t.assistant_channel(n) if n in t.assistants else t.general)
            )
            self.post(t, ch, n, "NOTE", t.orc_name(), f"ready to sleep: run `{t.cmd('sleep')} {n}`")
            self.say_line(f"{n}: cleaned; asked {t.orc_name()} to stop this session")
        else:
            self.say_line(f"{n}: already dark")

    def live_tabs(self):
        """{tab name: tmux target} for every tab in the codeteam tmux server; {} when that server is not there (tmux says
        "no server running", or "error connecting to" its socket with "No such file or directory" or, for a stale
        socket, "Connection refused"). Any other tmux failure raises RuntimeError with its exit code and stderr. Lines
        are split on newline (LF) only, since a window name may hold other line separators (U+2028, U+0085); a line
        that is not four tab-separated fields raises RuntimeError with that line."""
        r = self.tmux("list-windows", "-a", "-F", "#{session_name}\t#{window_index}\t#{window_name}\t#{pane_dead}")
        if r.returncode != 0:
            # No codeteam tmux server is a normal state: type_into then falls back to Terminal.
            if "no server running" in r.stderr or (
                "error connecting to" in r.stderr
                and ("No such file or directory" in r.stderr or "Connection refused" in r.stderr)
            ):
                return {}
            raise RuntimeError(f"tmux list-windows -a: exit {r.returncode}, stderr {r.stderr.strip()!r}")
        tabs = {}
        for line in r.stdout.removesuffix("\n").split("\n") if r.stdout else []:
            # tmux refuses a tab or newline in a name, so a line that is not four fields is a bad read: fail closed with the raw line.
            fields = line.split("\t")
            if len(fields) != 4:
                raise RuntimeError(f"tmux list-windows -a: unparseable line {line!r}")
            sess, idx, name, dead = fields
            if dead != "1":
                tabs[name] = f"={sess}:{idx}"
        return tabs

    def tab_of(self, t, team, n):
        return seat_display(t.m, n, team["lanes"])

    def tell_waiting_lanes(self, t, team, feature, by):
        for lane in team["lanes"]:
            p = self.await_file(t, lane)
            if not self.ports.files.exists(p):
                continue
            have = set(self.ports.files.read_text(p).split())
            if feature in have:
                self.post(
                    t,
                    t.lane_channel(lane),
                    by,
                    "NOTE",
                    seat_display(t.m, lane, team["lanes"]),
                    f"feature {feature} is on {t.target}: run pull-down",
                )
                have.discard(feature)
                self.ports.files.write_text(p, "".join(f"{x}\n" for x in sorted(have)))

    def waiting_files(self, t, n):
        """Inbox files addressed to n by name."""
        box, mine, found = t.inbox(n), self.own_names(t, n), []
        for f in sorted(self.ports.files.glob(box, "*.json")) if self.ports.files.exists(box) else []:
            try:
                m = json.loads(self.ports.files.read_text(f))
            except (OSError, ValueError):
                continue
            if mine & {x.strip() for x in m.get("to", "").split(",")}:
                found.append(f)
        return found

    def waiting_for(self, t, n):
        """Messages in n's inbox addressed to n by name: work it has not seen."""
        box, mine, found = t.inbox(n), self.own_names(t, n), []
        for f in sorted(self.ports.files.glob(box, "*.json")) if self.ports.files.exists(box) else []:
            try:
                m = json.loads(self.ports.files.read_text(f))
            except (OSError, ValueError):
                continue
            if mine & {x.strip() for x in m.get("to", "").split(",")}:
                found.append(m)
        return found
