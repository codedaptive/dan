# codechi:test zut
import re

import pytest

from dan.manifest.disk_budget import disk_budget_gb
from dan.model.errors import ManifestError


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({"disk": {"budget_gb": 40}}, 40.0, id="int"),
    pytest.param({"disk": {"budget_gb": 12.5}}, 12.5, id="float"),
    pytest.param({}, None, id="absent-table"),
    pytest.param({"disk": {}}, None, id="absent-key"),
    pytest.param({"disk": {"budget_gb": 0}}, ManifestError, id="zero"),
    pytest.param({"disk": {"budget_gb": -1}}, ManifestError, id="negative"),
    pytest.param({"disk": {"budget_gb": True}}, ManifestError, id="bool"),
    pytest.param({"disk": {"budget_gb": "40"}}, ManifestError, id="string"),
    pytest.param({"disk": {"budget_gb": []}}, ManifestError, id="list"),
])
def test_disk_budget_gb(manifest, expected):
    if expected is ManifestError:
        with pytest.raises(ManifestError, match=re.escape("[disk] budget_gb")):
            disk_budget_gb(manifest)
    else:
        result = disk_budget_gb(manifest)
        assert result == expected
        if expected is not None:
            assert type(result) is float
