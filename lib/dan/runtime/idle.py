from __future__ import annotations

import json

from dan.paths.new_stored_names import NEW_STORED
from dan.paths.old_stored_names import OLD_STORED
from dan.runtime.git import _git_env

from .resources import Resources

IDLE_SENDER = NEW_STORED.sender


class Idle(Resources):
    IDLE_SENDER = IDLE_SENDER

    def last_activity(self, t, n, e):
        times = [e.get("launched_at", 0), e.get("activity_floor", 0)]
        read = t.inbox(n) / "read"
        for f in self.ports.files.glob(read, "*.json") if self.ports.files.exists(read) else []:
            try:
                if json.loads(self.ports.files.read_text(f)).get("from") not in (OLD_STORED.sender, self.IDLE_SENDER):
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
