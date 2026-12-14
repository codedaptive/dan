"""Scripted seats for scheduler tests which do not need persistent state."""
import contextlib
from pathlib import Path
from types import SimpleNamespace


class FakeTeam:
    def __init__(self, d, keys):
        self.home = self.dir = Path(d)
        self.product = "fake"
        self.herdr_session = "test"
        self.cfg = {}
        self.cap, self.swap_idle_min, self.blocked_alert_min, self.poll_s, self.gather_s = 16, 20, 2, 2, 0
        self.disk_check_s = 0       # 0 turns the loop's disk check off; test_disk_watch covers it
        self.t = SimpleNamespace(manifest="/m.toml", inbox=lambda k: self.dir / "no-inbox" / k,
                                 m={"seats": {"orchestrator": "Orc-Fake"}},
                                 orc_name=lambda: "Orc-Fake", root=self.dir)
        self.ports = SimpleNamespace(seats=SimpleNamespace(inbox=self.t.inbox, session=self.t))
        self._sessions = [SimpleNamespace(key=k, display=f"Coord-{k}", kind="lane", agent=k, cwd=self.dir)
                          for k in keys]
        self.state = {}
        self.manifest = self.t.manifest

    @property
    def data(self):
        return getattr(self, "_data", SimpleNamespace(root=self.t.root, manifest=self.t.m))

    @data.setter
    def data(self, value):
        self._data = value

    def sessions(self):
        return self._sessions

    def load_state(self):
        return self.state

    def _read_state(self):
        return self.state

    def save_state(self, st, base=None):
        self.state = st

    def state_lock(self):
        return contextlib.nullcontext()

    def _write_state(self, st):
        self.state = st

    def update_state(self, key, fields):
        self.state.setdefault(key, {}).update(fields)

    def session(self, name):
        return next((s for s in self._sessions if name in (s.key, s.display, s.agent)), None)

    def held(self, key):
        return False

    launched = None

    def write_launch_script(self, s, resume_sid=None, mail=None):
        self.launched = (s.key, mail)
        return self.dir / "launch.sh", "sid-1"
