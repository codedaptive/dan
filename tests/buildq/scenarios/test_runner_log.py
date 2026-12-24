# codechi:test zut
import sys

import pytest

from dan.buildq.runner.runner_log import runner_log
from dan.buildq.runner.say import say


class BrokenStderr:
    def write(self, text):
        raise OSError(28, "No space left on device")

    def flush(self):
        raise OSError(28, "No space left on device")


@pytest.mark.parametrize("case", [
    pytest.param("primary", id="primary"),
    pytest.param("rotates", id="rotates-when-full"),
    pytest.param("fallback", id="falls-back-when-write-fails"),
    pytest.param("stderr", id="both-fail-goes-to-stderr"),
])
def test_runner_log(case, ports, world, tmp_path, monkeypatch, capsys):
    primary = world.q.parent / "buildq-runner.log"
    fallback_dir = tmp_path / "fallback"
    fallback = fallback_dir / "codeteam-buildq-runner.log"
    ports.files.ensure_folder(fallback_dir)
    ports.env["TMPDIR"] = str(fallback_dir)
    if case == "rotates":
        ports.files.write(primary, b"x" * 1048576)
    if case in ("fallback", "stderr"):
        append = ports.files.append

        def failing_append(path, data, **kwargs):
            if path == primary or case == "stderr":
                raise OSError(28, "No space left on device")
            return append(path, data, **kwargs)

        monkeypatch.setattr(ports.files, "append", failing_append)
    runner_log(ports, world.q, "test message")
    if case == "stderr":
        assert "test message" in capsys.readouterr().err
        return
    if case == "rotates":
        assert ports.files.read_bytes(world.q.parent / "buildq-runner.log.1") == b"x" * 1048576
    line = ports.files.read_text(fallback if case == "fallback" else primary)
    assert line.endswith("\n")
    assert len(line.splitlines()) == 1
    assert "pid=4242" in line
    assert "test message" in line


def test_say(monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stderr", BrokenStderr())
        assert say("test message") is None
