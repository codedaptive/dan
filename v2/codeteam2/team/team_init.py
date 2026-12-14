"""Team.__init__, bound in the class body in team/team.py."""
from pathlib import Path

from dan.manifest.runtime import runtime_settings

from .constants import CODETEAM2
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
    vars(self).update(runtime_settings(self.cfg, t.m.get("session_cache_ttl", "1h")))
