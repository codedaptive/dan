import sys
from pathlib import Path

import pytest
from dan.buildq.dependencies import Ports
from dan.testing.buildq import queue_services


@pytest.fixture
def ports(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "share"))
    from codeteam_buildq_rules import queue_rules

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
