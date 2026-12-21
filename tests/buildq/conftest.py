import sys

import pytest
from dan.buildq.dependencies import Ports
from dan.testing.buildq import queue_services


@pytest.fixture
def ports(tmp_path, monkeypatch):
    from dan.buildq.rules import queue_rules

    return Ports(**queue_services(tmp_path), rules=queue_rules(), python=sys.executable)


@pytest.fixture
def held(ports):
    from dan.buildq.slot.admission import runner_alive
    return lambda folder: runner_alive(ports, folder)


@pytest.fixture
def world(ports):
    from dan.testing.buildq import QueueWorld
    return QueueWorld(ports)


@pytest.fixture
def runner(world):
    from dan.buildq.runner.runner import Runner
    return Runner(world.ports, world.q, world.conf)


@pytest.fixture
def unreadable_files():
    from pathlib import Path

    from dan.fakes.clock import FakeClock
    from dan.fakes.files import FakeFiles

    class UnreadableFiles(FakeFiles):
        def read_bytes(self, path, *, offset=0, limit=None):
            if Path(path) in self.unreadable:
                raise OSError("unreadable")
            return super().read_bytes(path, offset=offset, limit=limit)

    def make(*folders, unreadable=()):
        files = UnreadableFiles(*folders, clock=FakeClock())
        files.unreadable = {Path(p) for p in unreadable}
        return files

    return make
