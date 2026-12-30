"""Scripted seats for scheduler tests which do not need persistent state."""
import contextlib
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.team_memory import FakeTeamMemory


class SessionList:
    holds = frozenset()

    def sessions(self):
        return self._sessions

    def held(self, key):
        return key in self.holds


class FakeTeam(SessionList):
    def __init__(self, d, keys):
        self.home = self.dir = Path(d)
        self.product = "fake"
        self.memory = FakeTeamMemory()
        self.herdr_session = "test"
        self.cfg = {}
        self.cap, self.swap_idle_min, self.blocked_alert_min, self.poll_s, self.gather_s = 16, 20, 2, 2, 0
        self.disk_check_s = 0
        self.t = SimpleNamespace(manifest="/m.toml", inbox=lambda k: self.dir / "no-inbox" / k,
                                 m={"seats": {"orchestrator": "Orc-Fake"}},
                                 orc_name=lambda: "Orc-Fake", root=self.dir)
        orc = SimpleNamespace(display=self.t.orc_name(), agent="", cwd=self.dir,
                              session_dir=self.dir / "design" / self.t.orc_name())
        targets = {k: SimpleNamespace(session_dir=self.dir / "workcrews" / k) for k in keys} | {"orc": orc}
        self.ports = SimpleNamespace(seats=SimpleNamespace(
            inbox=self.t.inbox, session=self.t, launch_target=lambda _team, key: targets[key]))
        self._sessions = [SimpleNamespace(key=k, display=f"Coord-{k}", kind="lane", agent=k, cwd=self.dir,
                                          harness="claude") for k in keys]
        self.state = {}
        self.manifest = self.t.manifest

    @property
    def data(self):
        return getattr(self, "_data", SimpleNamespace(root=self.t.root, manifest=self.t.m, assistants={}))

    @data.setter
    def data(self, value):
        self._data = value

    def team_json(self):
        return {"lanes": {}}

    def load_state(self):
        return self.state

    _read_state = load_state

    def save_state(self, st, base=None):
        self.state = st

    def state_lock(self):
        return contextlib.nullcontext()

    _write_state = save_state

    def update_state(self, key, fields):
        self.state.setdefault(key, {}).update(fields)

    def session(self, name):
        return next((s for s in self._sessions if name in (s.key, s.display, s.agent)), None)

    managed = session

    def launch_refusal(self, s: object, resume_sid: str | None = None) -> None:
        return None

    launched = None

    def write_launch_script(self, s, resume_sid=None, mail=None, start_id=None, binding=None, delivery_id=None):
        self.launched = (s.key, mail)
        return self.dir / "launch.sh", "sid-1"
