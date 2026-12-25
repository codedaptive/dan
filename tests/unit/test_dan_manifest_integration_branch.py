# codechi:test zut
import pytest

from dan.manifest.integration_branch import integration_branch


@pytest.mark.parametrize("m,expected", [
    pytest.param({"land": {"integration": "landed"}, "integration": "top"}, "landed", id="land-integration-wins"),
    pytest.param({"land": {"integration": "landed"}, "mode": "lab", "base": "trunk"}, "landed",
                 id="land-integration-wins-on-lab"),
    pytest.param({"mode": "lab", "base": "trunk", "integration": "top"}, "trunk", id="lab-with-base"),
    pytest.param({"mode": "lab"}, "main", id="lab-without-base"),
    pytest.param({"integration": "top"}, "top", id="top-level-integration"),
    pytest.param({}, "integration", id="nothing-set"),
    pytest.param({"land": {"integration": ""}, "integration": "top"}, "top", id="empty-land-integration-falls-through"),
])
def test_integration_branch(m, expected):
    assert integration_branch(m) == expected
