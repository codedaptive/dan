from unittest.mock import Mock

import pytest

from dan.adapters.native_cli_probe import NativeCliProbe
from dan.model.process import Result


@pytest.mark.parametrize("options,expected", [
    pytest.param({}, 30, id="default"),
    pytest.param({"timeout": 8}, 8, id="caller-deadline"),
])
def test_native_cli_probe_timeout(options, expected):
    proc = Mock()
    proc.run.return_value = Result(0)

    assert NativeCliProbe(proc, "agy").probe(**options) is None
    proc.run.assert_called_once_with(["agy", "--version"], timeout=expected)
