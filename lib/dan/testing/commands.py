"""A command runs on the same fake machine as its loop."""
import sys
from functools import partial
from operator import attrgetter
from types import SimpleNamespace
from unittest.mock import Mock

from dan.fakes.mailstore import FakeMailStore
from dan.fakes.memory_check_table import MemoryCheckTable
from dan.fakes.panes import FakePanes
from dan.ports.cli import CommandPorts
from dan.ports.plugin import PluginPorts
from dan.testing import scheduler as loop


def commands(*, clock=None, inbox=None, env=None, **overrides):
    values = dict(files=loop.files, clock=clock or loop.clock, proc=loop.machine.proc, git=loop.machine.git,
                  env=env or {}, inbox=inbox or loop.root / "creator-inbox.log", out=print,
                  err=partial(print, file=sys.stderr), open_team=Mock(), channels=attrgetter('ports.seats.session'), record_wait=Mock(), post=Mock(),
                  zone_folders=Mock(), someone_inside=Mock(), route_away=Mock(), memory_check=MemoryCheckTable())
    return CommandPorts(**(values | overrides))


def plugin_inputs(**overrides):
    values = dict(files=loop.files, clock=loop.clock, proc=loop.machine.proc, panes=FakePanes(loop.clock),
                  environ={}, home=loop.root, cwd=loop.root, python=sys.executable, herdr="herdr",
                  open_team=Mock(), out=print, prompt=Mock(), is_tty=Mock(), cbreak=Mock(), wait_key=Mock())
    return PluginPorts(**(values | overrides))


ORC = SimpleNamespace(key="orc", display="Orc-Codeteam", home=None)
KONG = SimpleNamespace(key="kong", display="Kong", home=None)
BILBY = SimpleNamespace(key="bilby", display="Bilby", home=None)


class SayStore(FakeMailStore):
    """Keep the add and mark flags separately to check broadcast wake policy."""
    def __init__(self):
        super().__init__(loop.clock)
        self.marks, self.add_flags = [], []

    def add(self, channel, sender, kind, recipient, target, body, ride=False, flags=0):
        self.add_flags.append(flags)
        return super().add(channel, sender, kind, recipient, target, body, ride, flags)

    def mark(self, mid, state, note=None, flags=0, only_from=None):
        self.marks.append((mid, state, note, flags))
        return super().mark(mid, state, note, flags, only_from)

    @property
    def deliveries(self):
        return [(row["recipient"], row["target"], row["body"]) for row in self.rows.values()]


class SayTeam:
    product = "codeteam"
    manifest = "/nonexistent/teams/codeteam.toml"

    def __init__(self):
        self.t = SimpleNamespace(assistants={}, managed=lambda ch: False,
                                 m={"seats": {"orchestrator": "Orc-Codeteam"}})
        self.ports = SimpleNamespace(seats=SimpleNamespace(session=self.t))
        self.data = SimpleNamespace(assistants=self.t.assistants, manifest=self.t.m)
        self.logged = []

    def sessions(self):
        return [ORC, KONG, BILBY]

    users = frozenset()

    def is_user(self, to):
        return to in self.users

    def session(self, name):
        return {"Orc-Codeteam": ORC, "orc": ORC, "Kong": KONG, "kong": KONG, "Bilby": BILBY}.get(name)

    managed = session

    def resolve_recipient(self, to, channel):
        return self.session(to) or ORC

    def mirror_to_channel_log(self, channel, sender, kind, to, text):
        self.logged.append((kind, to, text))
