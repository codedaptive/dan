# codechi:test rit
import pytest
from dan.buildq.xcode import constants


@pytest.mark.parametrize("value,relative", [("~/cas", "cas"), (None, "Library/Developer/moot-compilation-cache")],
                         ids=["home", "default"])
def test_cas_expands_home(ports, tmp_path, monkeypatch, value, relative):
    if value is not None:
        ports.env["MOOT_SWIFT_CAS"] = value
    assert constants.cache_path(ports) == str(tmp_path / relative)
