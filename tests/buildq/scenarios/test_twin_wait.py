# codechi:test zut
import pytest

from dan.buildq.slot.log_lines import log_lines
from dan.buildq.slot.twin_step import twin_step


@pytest.mark.parametrize(
    "job,pid_alive,runner_alive,beat_age,waited,stale,start_wait,action,code,tokens",
    [
        pytest.param(
            {"ticket": "20261220-021749-4ad9f8", "state": "done", "exit": 3, "started": 1.0, "pid": 42},
            True, True, 1, 5, 60, 10, "end", 3, ("20261220-021749-4ad9f8", "3"),
            id="twin-done-relays-exit",
        ),
        pytest.param(
            {"ticket": "20261219-221214-54d51b", "state": "running", "exit": None, "started": 1.0, "pid": 42},
            True, False, 120, 30, 60, 10, "wait", None, (),
            id="runner-gone-pid-alive-waits",
        ),
        pytest.param(
            {"ticket": "20261219-221214-54d51b", "state": "running", "exit": None, "started": 1.0, "pid": 42},
            False, False, 120, 30, 60, 10, "end", 75, ("20261219-221214-54d51b", "running", "runner"),
            id="runner-gone-pid-dead",
        ),
    ],
)
def test_twin_step(job, pid_alive, runner_alive, beat_age, waited, stale, start_wait, action, code, tokens):
    result = twin_step(
        job, pid_alive=pid_alive, runner_alive=runner_alive, beat_age=beat_age,
        waited=waited, stale=stale, start_wait=start_wait,
    )
    assert result.action == action
    assert result.code == code
    for token in tokens:
        assert token in result.line


@pytest.mark.parametrize(
    "carry,data,expected_lines,expected_carry,next_data,final_lines,final_carry",
    [
        pytest.param(
            b"", b"compiling\nrunning 3 te", ["compiling"], b"running 3 te",
            b"sts\nok", ["running 3 tests", "ok"], b"", id="output-copied",
        ),
    ],
)
def test_log_lines(carry, data, expected_lines, expected_carry, next_data, final_lines, final_carry):
    lines, carry = log_lines(carry, data, final=False)
    assert lines == expected_lines
    assert carry == expected_carry
    assert log_lines(carry, next_data, final=True) == (final_lines, final_carry)
