# codechi:test zut
import pytest

from dan.hooks.zone_guard.setter_names import setter_names


@pytest.mark.parametrize("command,args,expected", [
    pytest.param("set", ["-o", "pipefail", "-A", "PARALLEL", "--jobs"], True, id="set-options-array"),
    pytest.param("set", ["-A", "PARALLEL", "x"], True, id="set-array"),
    pytest.param("set", ["-o", "pipefail"], False, id="set-option-only"),
    pytest.param("read", ["PARALLEL"], True, id="read"),
    pytest.param("printf", ["-v", "PARALLEL", "%s", "x"], True, id="printf-variable"),
])
def test_setter_names(command, args, expected):
    assert ("PARALLEL" in setter_names(command, args)) is expected
