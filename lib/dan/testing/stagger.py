"""The scheduler clock shared by start, up and launch tests."""
import copy
from types import SimpleNamespace

from dan.testing import scheduler as loop
from dan.fakes.clock import FakeClock
from dan.fakes.hc_core import FakeHcCore
from dan.fakes.terminals import FakeTerminals
from dan.testing.scheduler_team import SessionList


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


class FakeTeam(SessionList):
    def __init__(self, keys, state):
        self.dir = loop.root
        self.product = "demo"
        self.herdr_session = "demo"
        self.home, self.manifest = self.dir, "demo.toml"
        self.data = SimpleNamespace(manifest={})
        self.disk = state
        self._sessions = [SimpleNamespace(key=k, agent=k, display=f"Coord-{k}", kind="staff") for k in keys]

    def render_roles(self):
        pass

    def approve_dirs(self, warn=None):
        return 0

    halted_flag = False

    def halted(self):
        return self.halted_flag

    def session(self, name):
        return next((s for s in self._sessions if s.key == name), None)

    managed = session

    def load_state(self):
        return copy.deepcopy(self.disk)


class _Views(FakeTerminals):
    def __init__(self, team, views):
        super().__init__()
        self.views = views
        self.polls = 0
        for seat in team.sessions():
            self.run(seat.key, str(team.dir), ["bash"], labels={"dan.team": team.product, "dan.seat": seat.agent})

    def list(self, labels=None, machine=None, finished=False):
        if finished or labels is None:
            return super().list(labels, machine, finished)
        self.polls += 1
        view = self.views[min(self.polls, len(self.views)) - 1]
        shown = set()
        for status, address, turn in view.values():
            if address is None:
                continue
            if self.get(address).turn < turn:
                self.report(address, "working")
            self.report(address, status)
            shown.add(address)
        return [t for t in super().list(labels, machine) if t.address in shown]


class FakeRuntime:
    def __init__(self, team, clock, views, result=True):
        self.team = team
        self.clock = clock
        self.terminals = _Views(team, views)
        self.result = result
        self.starts = []
        self.logs = []
        self.log = self.logs.append
        self.hc_core = FakeHcCore()

    @property
    def observes(self):
        return self.terminals.polls

    def name_tabs(self, tabs):
        pass

    def start(self, s, st, resume=False, reason="mail"):
        self.starts.append((s.key, resume, self.clock.t, self.observes))
        rec = {"starting_at": self.clock.t, "first_turn_seen": False, "address": self.terminals.get(s.key).address,
               "started_at": self.clock.t, "reason": reason, "parent": "", "previous_address": None,
               "ended_at": None, "exit_code": None}
        st.setdefault(s.key, {}).update(rec)
        self.team.disk.setdefault(s.key, {}).update(rec)
        return self.result


ABSENT = {}
A_NO_TURN = {"a": ("idle", "t1", 0)}
A_TURNED = {"a": ("idle", "t1", 1)}
