import importlib

import pytest

from buildq.xcode import constants


@pytest.mark.parametrize("value,relative", [("~/cas", "cas"), (None, "Library/Developer/moot-compilation-cache")],
                         ids=["home", "default"])
def test_cas_expands_home(tmp_path, monkeypatch, value, relative):
    try:
        with monkeypatch.context() as env:
            env.setenv("HOME", str(tmp_path))
            if value is None:
                env.delenv("MOOT_SWIFT_CAS", raising=False)
            else:
                env.setenv("MOOT_SWIFT_CAS", value)
            assert importlib.reload(constants).CAS == str(tmp_path / relative)
    finally:
        importlib.reload(constants)
