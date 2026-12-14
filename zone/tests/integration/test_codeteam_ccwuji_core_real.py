"""Check the installed ccwuji version in a disposable repository."""
import os
from shutil import which

import pytest
from dan.contracts.program.wuji import installed_wuji
from dan.model.wuji import MIN_VERSION

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("verb", [pytest.param("version", id="real-version")])
def test_ccwuji_require_version(tmp_path, monkeypatch, ccwuji_sandbox, verb):
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg-config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg-state"))
    *_, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a",), ("integration",))
    assert installed_wuji(which("ccwuji")).require_version(repo) >= MIN_VERSION
