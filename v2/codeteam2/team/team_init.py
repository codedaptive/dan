"""Team.__init__, bound in the class body in team/team.py."""
from pathlib import Path

from .constants import CODETEAM2, IDLE_EXIT_H
from .default_warm_s import default_warm_s
from .load_v1 import v1


# The runtime verbs v2 owns. Everything else (unit, squash, push-up, integrate, promote,
# approve, retire, snapshot, drop, sweep, backup, ...) stays codeteam v1's.
RUNTIME_VERBS = {"say", "watch", "await", "launch", "sleep", "status", "nudge", "compact-now"}


def __init__(self, manifest):
    self.manifest = str(Path(manifest).expanduser().resolve())
    self.t = v1.Team(self.manifest)
    t = self.t
    # Runtime commands in every role file point at codeteam2.
    orig_cmd = t.cmd
    t.cmd = lambda verb: (f"{CODETEAM2} {verb} {t.manifest}" if verb in RUNTIME_VERBS else orig_cmd(verb))
    self.cfg = dict(t.m.get("v2", {}))
    self.product = t.product
    self.home = t.home
    self.dir = t.home / "v2"
    self.dir.mkdir(parents=True, exist_ok=True)
    (self.dir / "launch").mkdir(exist_ok=True)
    self.herdr_session = self.cfg.get("herdr_session", "codeteam")
    self.swap_idle_min = float(self.cfg.get("swap_idle_min", 20))
    self.blocked_alert_min = float(self.cfg.get("blocked_alert_min", 2))
    self.poll_s = float(self.cfg.get("poll_s", 2))
    # Seconds a message waits for others to join its prompt (bounded; 0 delivers at once).
    self.gather_s = float(self.cfg.get("gather_s", 30))
    # A session whose turn ended within warm_s is prompted at once (its prompt cache is warm).
    # By default this follows the cache lifetime the team's sessions are launched with.
    self.warm_s = float(self.cfg.get("warm_s", default_warm_s(t.m.get("session_cache_ttl", "1h"))))
    # A session idle this long with nothing waiting is ended, except those the user talks to
    # (keep_awake) and one whose pane shows a subagent's view or whose input box holds unsent text; a lane
    # ended this way gets its zone folder's build output cleaned once it has exited. 0: never.
    self.idle_exit_min = float(self.cfg.get("idle_exit_h", IDLE_EXIT_H)) * 60
    # idle_mode "clear": an idle session files a handoff to moot and is cleared (scheduler/runtime_idle_clear.py);
    # anything else is "compact", the default, so nothing changes until a team turns it on (Bob, creator #17517).
    self.idle_mode = "clear" if self.cfg.get("idle_mode") == "clear" else "compact"
    # typing_guard: hold a session's mail while its input box holds unsent text; it governs only that hold,
    # and the walk out of a subagent's view waits on a draft whatever it says. draft_alert_min: tell Bob,
    # once per episode, when unsent text or a subagent's view has held the session this long while real
    # (not ride-along) mail is queued for it.
    self.typing_guard = bool(self.cfg.get("typing_guard", True))
    self.draft_alert_min = float(self.cfg.get("draft_alert_min", 10))
    # v1's patrol checks, every patrol_min (0: off); findings ride along; only kinds in WAKES wake.
    self.patrol_min = float(self.cfg.get("patrol_min", 30))
    # Push the team's branches to GitHub this often (v1's backup rules; 0: off).
    self.backup_min = float(self.cfg.get("backup_min", 60))
    # Mail waiting when a session starts goes in its first prompt.
    self.mail_in_first_prompt = bool(self.cfg.get("mail_in_first_prompt", True))
    # Claude Code's unattended retry mode: waits out 429/529 and usage limits by itself.
    self.retry_watchdog = bool(self.cfg.get("retry_watchdog", True))
