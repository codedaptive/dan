import signal
import sys
from pathlib import Path

import pytest
from dan.buildq.dependencies import Ports
from dan.testing.buildq import queue_services


@pytest.fixture(autouse=True)
def restore_signal_handlers():
    signals = (signal.SIGINT, signal.SIGHUP, signal.SIGTERM)
    handlers = {signum: signal.getsignal(signum) for signum in signals}
    yield
    for signum, handler in handlers.items():
        signal.signal(signum, handler)


@pytest.fixture
def ports(tmp_path, monkeypatch):
    from dan.buildq.rules import queue_rules
    from dan.buildq.slot.write_stream import write_stream

    return Ports(**queue_services(tmp_path), rules=queue_rules(), python=sys.executable, write_stream=write_stream)


@pytest.fixture
def install_output(monkeypatch, capsys):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "bin"))
    from buildq.install_service import install_service

    def run(install, ports):
        code = install_service(install, ports)
        stdout, stderr = capsys.readouterr()
        if code == 0:
            assert stderr == ""
            return code, stdout
        assert stdout == ""
        return code, stderr

    return run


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
def broken_stderr():
    class BrokenStderr:
        def write(self, text):
            raise OSError(28, "No space left on device")

        def flush(self):
            raise OSError(28, "No space left on device")

    return BrokenStderr()
