"""Receipt commands must not be wrapped in a second Jin invocation."""
import pytest
from dan.zone.invokes_ccjin import invokes_ccjin


@pytest.mark.parametrize("script,expected", [
    ("ccjin run pkg-test", True),
    ("true\n/opt/tools/jin run pkg-test", True),
    ('if [ "$X" = unit ]; then ccjin run pkg-test; else ccjin run pkg-zone; fi', True),
    ("ccjin run -- python3 -m pytest -q pkg/tests && ccjin run pkg-test", True),
    ("env CHECK=1 ccjin run -- python3 -m pytest pkg/tests/test_mod.py", True),
    ("echo ccjin run pkg-test", False),
    ("echo 'x && ccjin run'", False),
])
def test_ccjin_command_position(script, expected):
    command = ["env", "CODETEAM_CCJIN_INNER=1", "sh", "-c", script]
    assert invokes_ccjin(command, {"ZONE_CCJIN": "/opt/tools/jin"}) is expected
