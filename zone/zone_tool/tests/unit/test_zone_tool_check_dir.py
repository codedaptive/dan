"""Cache-state eviction not exposed by the check command."""
from types import SimpleNamespace

from zone_tool.run_check import run_check


def test_new_tree_drops_other_cached_scopes(monkeypatch, tmp_path):
    for name in ("ZONE_CHECK", "CODETEAM_TEST_GROUP", "GROUP"):
        monkeypatch.delenv(name, raising=False)
    for directory in ("pk/A", "pk/B"):
        (tmp_path / directory).mkdir(parents=True)
    monkeypatch.setenv("ZONE_CHECK_CMD", "true")
    monkeypatch.setattr("subprocess.run", lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout="", stderr=""))
    guards = {"checks": {}}
    run_check(tmp_path, "pk/A", "h1", guards)
    run_check(tmp_path, "pk/B", "h1", guards)
    run_check(tmp_path, "pk/A", "h2", guards)
    assert set(guards["checks"]) == {"pk/A"}
