# codechi:test zut
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from dan.scheduler.runtime import Runtime


@pytest.mark.parametrize("times, counts, enabled, error", [
    pytest.param([0, 60, 299, 300, 600], [1, 1, 1, 2, 3], True, None, id="five-minute-interval"),
    pytest.param([0, 300], [0, 0], False, None, id="disabled"),
    pytest.param([0], [1], True, OSError("gone"), id="error-logged"),
])
def test_forward_retry(times, counts, enabled, error):
    team = SimpleNamespace()
    retrier = Mock(side_effect=error)
    rt = SimpleNamespace(team=team, forward_retrier=retrier if enabled else None, log=Mock())
    st = {}
    for at, count in zip(times, counts):
        Runtime.forward_retry(rt, st, 1000 + at)
        assert retrier.call_args_list == [call(team, rt)] * count
    if error:
        rt.log.assert_called_once()
        assert rt.log.call_args.args[0].startswith("forward retry: OSError: gone")
    else:
        rt.log.assert_not_called()


def test_runtime_forward_retrier_default():
    ports = SimpleNamespace(clock=None, files=None, panes=None, store=None, transport=None)
    rt = Runtime(SimpleNamespace(), ports, object(), object())
    assert rt.forward_retrier is None
