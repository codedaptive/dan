# codechi:test zit
import re
import signal

import pytest
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.watch_build import watch_build
from dan.model.process import Result
from dan.paths.env_name import env_name


@pytest.mark.parametrize("scheme, output", [("FakeScheme", "Compiling FakeTarget")])
def test_slot_xcodebuild_silence(ports, capsys, scheme, output):
    ports.env[env_name("CODETEAM_XCODEBUILD_SILENCE")] = "2"
    ports.proc.programs["xcodebuild"] = lambda call: (300, Result(0, b"Compiling FakeTarget\n"))
    ports.proc.programs["ps"] = lambda call: (0, Result(0, b"100 1 00:00.00\n" if "time=" in call.argv[-1] else b"100 1\n"))
    returncode = watch_build(ports, ForwardSignals(ports), "xcodebuild", ["-scheme", scheme, "build-for-testing"])
    stdout = b"".join(data for stream, data in ports.proc.forwarded if stream == 1).decode()
    stderr = capsys.readouterr().err
    assert returncode == 124
    assert output in stdout
    failed = [line for line in stderr.splitlines() if line.startswith("FAILED:")]
    assert len(failed) == 1
    assert failed[0].startswith(f"FAILED: {scheme}: ")
    assert re.search(r"printed nothing for \d+\.\d min \(hung: ", failed[0])
    assert f"last output: {output}" in failed[0]
    assert not ports.proc.pid_alive(100)
    assert ports.proc.processes[100].exit_signal == signal.SIGTERM
