# codechi:test zit
import sys
from types import SimpleNamespace

import pytest

from dan.buildq.runner.serve_loop import serve_loop
from dan.paths.env_name import env_name


@pytest.mark.parametrize("errors", [
    pytest.param(2, id="stderr-raises-keeps-looping"),
])
def test_serve_loop(errors, ports, world, monkeypatch):
    calls = []

    def tick():
        calls.append(1)
        if len(calls) <= errors:
            raise RuntimeError("tick failed")
        raise KeyboardInterrupt

    class BrokenStderr:
        def write(self, text):
            raise OSError(28, "No space left on device")

        def flush(self):
            raise OSError(28, "No space left on device")

    ports.env.pop(env_name("CODETEAM_BUILDQ_IDLE_EXIT"), None)
    lock = ports.files.lock(world.q / ".runner-lock")
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stderr", BrokenStderr())
        with pytest.raises(KeyboardInterrupt):
            serve_loop(SimpleNamespace(ports=ports, tick=tick), world.q, lock, False)
    assert len(calls) == errors + 1
