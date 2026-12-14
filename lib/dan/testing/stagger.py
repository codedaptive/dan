"""The scheduler clock shared by start, up and launch tests."""
import copy
from types import SimpleNamespace

from dan.fakes.clock import FakeClock


class Clock(FakeClock):
    """Scheduler observations start at 1000. Keep each requested sleep for stagger assertions."""
    def __init__(self):
        super().__init__(1000.0)
        self.sleeps = []

    @property
    def t(self):
        return self.now()

    @t.setter
    def t(self, value):
        self.wall_ns = round(value * 1_000_000_000)

    def sleep(self, s):
        self.sleeps.append(s)
        super().sleep(s)


class Sink:
    def __init__(self, lines):
        self.lines = lines

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def write(self, text):
        self.lines.append(text)


class FakePath:
    def __init__(self, sink):
        self.sink = sink

    def __truediv__(self, name):
        return self

    def exists(self):
        return False

    def write_text(self, text):
        pass

    def unlink(self, missing_ok=False):
        pass

    def open(self, mode):
        return Sink(self.sink)


class FakeTeam:
    def __init__(self, keys, state):
        self.dir = FakePath([])
        self.product = "demo"
        self.herdr_session = "demo"
        self.t = SimpleNamespace(home=self.dir, manifest="demo.toml")
        self.disk = state
        self._sessions = [SimpleNamespace(key=k, display=f"Coord-{k}", kind="staff") for k in keys]

    def render_roles(self):
        pass

    def approve_dirs(self, warn=None):
        return 0

    def halted(self):
        return False

    def held(self, key):
        return False

    def sessions(self):
        return self._sessions

    def session(self, name):
        return next((s for s in self._sessions if s.key == name), None)

    def load_state(self):
        return copy.deepcopy(self.disk)


class FakeRuntime:
    """observe() returns views[i] on its i-th call (the last one repeats); cmd_up makes the first call itself."""

    def __init__(self, team, clock, views):
        self.team = team
        self.clock = clock
        self.views = views
        self.observes = 0
        self.starts = []
        self.logs = []
        self.log = self.logs.append
        self.herdr = SimpleNamespace(ensure_server=lambda path: False)

    def workspace(self):
        return "ws-1"

    def observe(self, ws):
        self.observes += 1
        return self.views[min(self.observes, len(self.views)) - 1]

    def start(self, s, st, resume=False):
        self.starts.append((s.key, resume, self.clock.t, self.observes))
        rec = {"starting_at": self.clock.t, "first_turn_seen": False, "start_completion": 0, "start_term": "t1"}
        st.setdefault(s.key, {}).update(rec)
        self.team.disk.setdefault(s.key, {}).update(rec)
        return True


ABSENT = {"a": ("absent", None, None), "b": ("absent", None, None)}
A_NO_TURN = {"a": ("idle", None, 1, 0, "t1"), "b": ("absent", None, None)}
A_TURNED = {"a": ("idle", None, 2, 1, "t1"), "b": ("absent", None, None)}
