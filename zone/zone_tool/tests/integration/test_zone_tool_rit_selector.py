"""zone-tool test-one passes the RIT selector a calling zone's RIT step exports to the tests it runs (D525).

Children drop CODETEAM_* but a keep list, and the list lacked CODETEAM_RIT_SELECTOR, so a test that picks its RITs
by the selector (a conftest) never saw it (Orc-Codeteam-jj #4526).
"""

import os
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def test_one_children_keep_the_rit_selector_and_drop_team_variables(zt, tmp_path, monkeypatch, patch_zt):
    (tmp_path / "pkg" / "tests").mkdir(parents=True)
    (tmp_path / "pkg" / "tests" / "test_a.py").write_text("def test_a(): pass\n")
    for name in ("CODETEAM_KINDS_BY_NAME", "GROUP", "CODETEAM_OWNS", "CODETEAM_TEST_GROUP"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CODETEAM_RIT_SELECTOR", "rit_")
    monkeypatch.setenv("CODETEAM_MANIFEST", "/live/team.toml")
    monkeypatch.setenv("ZONE_PYTHON", "fixed-python")
    patch_zt("top", lambda: tmp_path)
    calls = []
    monkeypatch.setattr(zt.subprocess, "run",
                        lambda cmd, **kw: calls.append((cmd, kw["env"])) or SimpleNamespace(returncode=0))

    class Popen:
        def __init__(self, cmd, **kw):
            calls.append((cmd, kw["env"]))
            self.stdout = iter(())

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def wait(self):
            return 0

    monkeypatch.setattr(zt.subprocess, "Popen", Popen)
    assert zt.cmd_test_one(["pkg"]) == 0
    [(cmd, env)] = calls
    assert cmd == ["fixed-python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "pkg"]
    assert env["CODETEAM_RIT_SELECTOR"] == "rit_"
    assert "CODETEAM_MANIFEST" not in env
