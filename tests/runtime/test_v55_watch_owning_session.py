# codechi:test zut
import signal

import pytest

from dan.model.errors import ProcessError
from dan.model.process import Result


@pytest.mark.parametrize(
    "commands,gone,fault,expected",
    [
        pytest.param(["claude --resume"], False, None, 100, id="start"),
        pytest.param(["worker", "/home/user/.local/bin/claude --resume"], False, None, 101, id="local-bin-ancestor"),
        pytest.param(["/opt/bin/claude"], False, None, 100, id="path-ending"),
        pytest.param(["wrapper claude --resume"], False, None, 100, id="bare-word"),
        pytest.param(["claudette"], False, None, None, id="near-miss"),
        pytest.param(["worker"], False, None, None, id="parent-one"),
        pytest.param(["claude"], True, None, None, id="start-gone"),
        pytest.param(["worker"] * 8 + ["claude"], False, None, None, id="ninth-step"),
        pytest.param(["worker"] * 7 + ["claude"], False, None, 107, id="eighth-step"),
        pytest.param(["worker", "claude"], False, ("parent", ProcessError("unreadable")), None, id="parent-fails"),
        pytest.param(["worker", "claude"], False, ("command", ProcessError("unreadable")), None, id="command-fails"),
        pytest.param(["worker", "claude"], False, ("command", None), 101, id="blank-command"),
    ],
)
def test_owning_session(runtime_session, monkeypatch, commands, gone, fault, expected):
    proc = runtime_session.ports.proc
    for command in commands:
        proc.programs[command.split()[0]] = lambda request: (3600, Result(0))
    pids = [proc.spawn_detached(command.split()) for command in commands]
    for child, parent in zip(pids, pids[1:]):
        proc.processes[child].parent = parent
    if gone:
        proc.signal(pids[0], signal.SIGTERM)
    if fault:
        method, answer = fault
        real = getattr(proc, method)

        def faulty(pid):
            if pid != pids[0]:
                return real(pid)
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr(proc, method, faulty)
    runtime_session.ports.parent_pid = lambda: pids[0]

    assert runtime_session._owning_session() == expected
