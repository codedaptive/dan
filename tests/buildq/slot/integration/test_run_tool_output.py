# codechi:test zit
import pytest
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.run_tool import run_tool
from dan.model.process import Result


@pytest.mark.parametrize("with_log", [
    pytest.param(True, id="output-to-private-log"),
    pytest.param(False, id="output-without-log"),
])
def test_run_tool_output(ports, world, with_log):
    ports.proc.programs["ccjin"] = lambda call: (0, Result(0, b"progress\n", b"warning\n"))
    log = world.q / "slot.log"
    if with_log:
        code = run_tool(ports, ForwardSignals(ports), "ccjin", ["prove"], log=log)
    else:
        code = run_tool(ports, ForwardSignals(ports), "ccjin", ["prove"])
    assert code == 0
    assert ports.files.exists(log) is with_log
    assert ports.proc.forwarded == [(1, b"progress\n"), (2, b"warning\n")]
    if with_log:
        assert ports.files.info(log).mtime == 1_800_000_000
        assert ports.files.info(log).mode == 0o600
        assert ports.files.read_bytes(world.q / "slot.out") == b"progress\n"
        assert ports.files.read_bytes(world.q / "slot.err") == b"warning\n"
        assert ports.files.info(world.q / "slot.out").mode == 0o600
        assert ports.files.info(world.q / "slot.err").mode == 0o600
