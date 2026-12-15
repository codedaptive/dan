from __future__ import annotations

import json
from datetime import datetime

from dan.runtime.api_resume.wake import cron_lock
from dan.runtime.git import _git_env

from .resources import Resources
from .team import Team

IDLE_SENDER = "codeteam"


class Idle(Resources):
    IDLE_SENDER = IDLE_SENDER

    def cmd_tick(self, t: Team, args):
        """Cron, hourly. 1 h idle: /exit; if it stays, ask; then a precise kill of the
        one recorded PID. 3 h idle: /compact, reached only when CT_EXIT_HOURS is set above CT_COMPACT_HOURS. /exit, its
        Enter and /compact go only to the pane type_checked finds owned by the recorded pid with its recorded start time;
        a session recorded before identities were still gets /compact. Asleep sessions are skipped."""
        rt = self._rt()
        _lock = cron_lock(self, t)  # Retain the descriptor until the tick ends.
        team = self.load_team(t)
        reg = self.load_json(self.registry_file(t), {})
        now = self.ports.clock.now()
        for n, e in sorted(reg.items()):
            if e.get("state") != "awake" or not t.managed(n):
                continue
            if not rt.alive(e.get("pid")):
                self.put_to_sleep(t, team, n, e, "process ended")
                continue
            idle_h = (now - self.last_activity(t, n, e)) / 3600
            if e.get("pending_exit"):
                answer = self.idle_reply(t, team, n, e["pending_exit"])
                if answer == "busy":
                    e.update(pending_exit=None, activity_floor=now)
                    self.say_line(f"{n}: busy; idle reset")
                elif rt.precise_kill(n, e):
                    self.put_to_sleep(t, team, n, e, f"kill after idle check ({answer or 'no answer'})")
                continue
            if idle_h >= self.EXIT_AFTER_H:
                if not self.type_checked(t, team, n, e, "/exit", stop=True):
                    continue
                self.say_line(f"{n}: idle {idle_h:.1f} h, /exit")
                if not rt.wait_gone(e["pid"], 3):
                    # Running background shells (the watcher) open an exit menu;
                    # its first choice, "Exit and stop tasks", is selected.
                    self.type_checked(t, team, n, e, "", stop=True)
                if rt.wait_gone(e["pid"], 15):
                    self.put_to_sleep(t, team, n, e, "/exit")
                else:
                    self.post(
                        t,
                        self.session_channel(t, team, n),
                        self.IDLE_SENDER,
                        "REQUEST",
                        n,
                        f"Idle check: reply `{t.cmd('say')} {n} {n} ANSWER {self.IDLE_SENDER} idle` or `... busy`.",
                    )
                    e["pending_exit"] = now
                continue
            if idle_h >= self.COMPACT_AFTER_H:
                tried = e.get("compact_try")
                if tried and tried > self.last_activity(t, n, e):
                    count = rt.compact_count(e)
                    if count is not None and count > e.get("compact_count_at_try", 0):
                        e["compacted_at"] = tried
                        continue
                    if count is None:
                        continue
                    e["compact_fail"] = e.get("compact_fail", 0) + 1
                e["compact_count_at_try"] = rt.compact_count(e) or 0
                e["compact_try"] = now
                self.say_line(f"{n}: idle {idle_h:.1f} h, /compact")
                self.type_checked(t, team, n, e, "/compact", stop=False)
        # Merge, not overwrite: keep any entry relaunched while this tick ran.
        with self.registry_txn(t) as fresh:
            for n, e in reg.items():
                if n not in fresh or fresh[n].get("launched_at") == e.get("launched_at"):
                    fresh[n] = e

    def idle_reply(self, t, team, n, since):
        """'idle', 'busy' or '' from the session's ANSWER to codeteam after `since`."""
        ch = self.session_channel(t, team, n)
        if not self.ports.files.exists(ch):
            return ""
        for line in reversed(self.ports.files.read_text(ch, errors="ignore").splitlines()[-200:]):
            parts = [x.strip() for x in line.split("|")]
            if len(parts) < 4:
                continue
            try:
                when = datetime.strptime(parts[0], "%Y-%m-%d %H:%M").timestamp()
            except ValueError:
                continue
            if when < since - 60:
                break
            if parts[1] in self.own_names(t, n) and self.IDLE_SENDER in parts[2]:
                text = parts[3].lower()
                return "busy" if "busy" in text else "idle" if "idle" in text else ""
        return ""

    def last_activity(self, t, n, e):
        times = [e.get("launched_at", 0), e.get("activity_floor", 0)]
        read = t.inbox(n) / "read"
        for f in self.ports.files.glob(read, "*.json") if self.ports.files.exists(read) else []:
            try:
                if json.loads(self.ports.files.read_text(f)).get("from") != self.IDLE_SENDER:
                    times.append(self.ports.files.info(f).mtime)
            except (OSError, ValueError):
                continue
        return max(times)

    def put_to_sleep(self, t, team, n, e, how):
        if n in team["lanes"] and t.sleep_clean and not team["lanes"][n].get("ref"):
            r = self.ports.run(
                t.sleep_clean,
                shell=True,
                cwd=self.lane_wt(t, n, team["lanes"][n]),
                capture_output=True,
                text=True,
                env=_git_env(self.ports),
            )
            self.say_line(f"{n}: `{t.sleep_clean}` exit {r.returncode}")
        e.update(
            state="asleep", pid=None, birth=None, pending_exit=None, asleep_since=self.ports.clock.now(), slept_by=how
        )
        self.say_line(f"{n}: asleep ({how})")

    @staticmethod
    def session_channel(t, team, n):
        if n in team["lanes"]:
            return t.lane_channel(n)
        if n in t.assistants:
            return t.assistant_channel(n)
        return t.general
