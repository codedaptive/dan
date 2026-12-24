# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.manifest.landing import land_v55, landing_branch
from dan.model.errors import ManifestError


@pytest.mark.parametrize("manifest,expected", [
    pytest.param({}, False, id="no-land"),
    pytest.param({"land": {}}, False, id="land-neither-key"),
    pytest.param({"land": 1}, False, id="land-not-a-table"),
    pytest.param({"land": {"enabled": True}}, True, id="enabled-true-v55-missing"),
    pytest.param({"land": {"enabled": True, "v55": False}}, False, id="enabled-true-v55-false"),
    pytest.param({"land": {"v55": True}}, True, id="v55-true-enabled-missing"),
    pytest.param({"land": {"enabled": False, "v55": True}}, True, id="v55-true-enabled-false"),
    pytest.param({"land": {"enabled": True, "v55": "true"}}, False, id="v55-string-true"),
    pytest.param({"land": {"enabled": True, "v55": 1}}, False, id="v55-integer-one"),
    pytest.param({"land": {"enabled": "true"}}, False, id="enabled-string-true"),
    pytest.param({"land": {"enabled": 1}}, False, id="enabled-integer-one"),
])
def test_land_v55(manifest, expected):
    assert land_v55(SimpleNamespace(m=manifest)) is expected


LINES = {"lines": [{"develop": "develop-1.x"}, {"develop": "develop-2.x"}, {"develop": "release"}]}


@pytest.mark.parametrize("manifest,kwargs,expected", [
    pytest.param({}, {}, "landing", id="omitted-default"),
    pytest.param({"land": {"landing": "lnd"}}, {}, "lnd", id="omitted-configured"),
    pytest.param({}, {"line": None}, "landing", id="none-default"),
    pytest.param({"branches": 3, "land": {"landing": "lnd"}}, {"line": None}, "lnd", id="none-ignores-branches"),
    pytest.param({}, {"line": "main"}, "landing", id="first-default-base"),
    pytest.param({"base": "dev", "land": {"landing": "lnd"}}, {"line": "dev"}, "lnd", id="first-custom-base"),
    pytest.param({"branches": LINES, "land": {"landing": "lnd"}}, {"line": "develop-1.x"}, "lnd", id="first-configured"),
    pytest.param({"branches": LINES}, {"line": "develop-1.x"}, "landing", id="first-default"),
    pytest.param({"mode": "lab", "branches": LINES}, {"line": "develop-1.x"}, "develop-1.x", id="first-lab"),
    pytest.param({"mode": "lab"}, {"line": "main"}, "main", id="first-lab-default-base"),
    pytest.param({"branches": LINES, "land": {"landing": "lnd"}}, {"line": "develop-2.x"}, "lnd-2.x", id="later-factory"),
    pytest.param({"branches": LINES}, {"line": "develop-2.x"}, "landing-2.x", id="later-default"),
    pytest.param({"branches": LINES, "land": {"landing": "lnd"}}, {"line": "release"}, "lnd-release", id="later-no-prefix"),
    pytest.param({"mode": "lab", "branches": LINES}, {"line": "develop-2.x"}, "develop-2.x", id="later-lab"),
    pytest.param({"branches": LINES}, {"line": "unknown"}, ManifestError, id="unknown"),
])
def test_landing_branch(manifest, kwargs, expected):
    if expected is ManifestError:
        with pytest.raises(ManifestError):
            landing_branch(SimpleNamespace(m=manifest), **kwargs)
    else:
        assert landing_branch(SimpleNamespace(m=manifest), **kwargs) == expected
