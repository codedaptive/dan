# codechi:test zut
import pytest

from dan.runtime.is_zone_head import is_zone_head


@pytest.mark.parametrize("branch,expected", [
    pytest.param("zone/cli", True, id="zone"),
    pytest.param("zone/1.x/cli", True, id="versioned-zone"),
    pytest.param("zone-replay/1.x/cli/base", True, id="zone-replay"),
    pytest.param("zone-replay/x", True, id="zone-replay-short"),
    pytest.param("checkpoint/a", True, id="checkpoint"),
    pytest.param("checkpointx/a", False, id="checkpoint-lookalike"),
    pytest.param("zonex/x", False, id="zonex"),
    pytest.param("zone-x/y", False, id="zone-dash"),
    pytest.param("feature/zone/x", False, id="nested-zone"),
    pytest.param("main", False, id="ordinary"),
])
def test_is_zone_head(branch, expected):
    assert is_zone_head(branch) is expected
