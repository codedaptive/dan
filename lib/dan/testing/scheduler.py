"""Shared in-memory machine for one scheduler scenario."""
import datetime as dt
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.herdr_app import FakeHerdrApp
from dan.fakes.mailstore import FakeMailStore
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.ports.scheduler import SchedulerPorts
from dan.testing.patrol import patrol_ports
from dan.timefmt.stamp import Stamp, stamp

COMPACT = ["/refocus", "/prepare-for-compact",
           "/compact Keep the Refocus report and the handoff above verbatim as the working state. "
           "Summarize everything before them in a few lines.", "/recover-from-compact"]


def utc_stamp(t):
    return stamp(t, Stamp.METRICS).replace("+00:00", "Z")


class FakeStore(FakeMailStore):
    """The historical fixed-time rows, including access for tests simulating concurrent writers."""

    TS = "2026-11-09T12:00:00+00:00"

    def __init__(self):
        super().__init__(FakeClock(dt.datetime.fromisoformat(self.TS).timestamp()), zone=dt.timezone.utc)


def reset(folder):
    global root, clock, files, machine, context, model_turns
    root = folder
    model_turns = root / "model-turns.json"
    context = {}
    clock = FakeClock(1_800_000_000)
    files = FakeFiles(root, clock=clock, home=root / "home")
    machine = SimpleNamespace(**vars(patrol_ports(files, clock)), proc=FakeProc(clock))


def write(path, data, *, mtime=None):
    files.ensure_folder(Path(path).parent)
    prior = clock.wall_ns
    if mtime is not None:
        clock.wall_ns = round(mtime * 1e9)
    try:
        files.write(path, data)
    finally:
        clock.wall_ns = prior


def capture_job(proc, executable, calls):
    def record(request):
        calls.append(request)
        return 60, Result(0)

    proc.programs[executable] = record


def scheduler_ports(*, panes, store, transport, readings, **options):
    return SchedulerPorts(**vars(machine), panes=panes, store=store, transport=transport,
                          screen=readings.screen, question=readings.question,
                          **{"herdr_app": FakeHerdrApp()} | options)


def repository(repo, branches=()):
    git = machine.session_git
    git.init(str(repo))
    git.commit(str(repo), "initial", allow_empty=True)
    for branch in branches:
        git.create_branch(str(repo), branch, "HEAD")
    return git
