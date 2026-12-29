# codechi:test zut
import pytest

from dan.model.harness.harness import Harness
from dan.model.harness.selection import Selection
from dan.runtime.native_launch_argv import native_launch_argv


@pytest.mark.parametrize("harness,model,thread_id,expected", [
    pytest.param(Harness.AGY, "gemini-pro", None,
                 ["/pilot/agy", "--model", "gemini-pro"], id="agy-launch"),
    pytest.param(Harness.AGY, "gemini-pro", "thread 42",
                 ["/pilot/agy", "--model", "gemini-pro", "--conversation", "thread 42"], id="agy-resume"),
    pytest.param(Harness.GROK, "grok-code", None,
                 ["/pilot/grok", "--model", "grok-code", "--cwd", "/work/seat folder"], id="grok-launch"),
    pytest.param(Harness.GROK, "grok-code", "thread 42",
                 ["/pilot/grok", "--model", "grok-code", "--cwd", "/work/seat folder",
                  "--resume", "thread 42"], id="grok-resume"),
])
def test_native_launch_argv(harness, model, thread_id, expected):
    assert native_launch_argv(f"/pilot/{harness.value}", "/work/seat folder",
                              Selection(harness, model), thread_id) == expected
