"""Doc-Level carry through the real landing command and ccwuji."""
import importlib
import os
import shutil
import subprocess
from types import SimpleNamespace

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

setup = importlib.import_module("land-v55-setup")


@pytest.mark.parametrize("dropped", [pytest.param(False, id="ccwuji-first-squash"),
                                      pytest.param(True, id="ccwuji-first-squash-dropped")])
def test_squash_carries_ccwuji_member_level(ccwuji_sandbox, tmp_path, monkeypatch, dropped):
    # ccwuji_sandbox (shared's) points codeteam_jj.CCWUJI at the release candidate; this test runs the ccwuji on PATH
    # (the installed release) and sets its own team below.
    cl = setup.land_module(monkeypatch, tmp_path, "land_squash_ccwuji_real")
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", shutil.which("ccwuji"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg-config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg-state"))
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[land]\nv55 = true\nhistory = "ccwuji"\n'
                        '[[lanes]]\nname = "a"\npath = "a"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    subprocess.run(["git", "init", "--bare", str(tmp_path / "origin.git")], check=True, capture_output=True)
    for args in (("init", "-b", "main"), ("config", "user.name", "Test"),
                 ("config", "user.email", "test@example.invalid")):
        setup.git(repo, *args)
    (repo / "a").mkdir()
    (repo / "a/file").write_text("base\n")
    (repo / "docs").mkdir()
    (repo / "docs/A.md").write_text("base\n")
    for args in (("add", "-A"), ("commit", "-m", "base"),
                 ("remote", "add", "origin", str(tmp_path / "origin.git")), ("push", "origin", "main"),
                 ("branch", "integration"), ("branch", "zone/a")):
        setup.git(repo, *args)
    cl.codeteam_jj.setup_repo(repo, base="main", integration="integration", zones={"a": ["a"]})
    setup.git(repo, "checkout", "-q", "zone/a")
    (repo / "a/file").write_text("work\n")
    (repo / "docs/A.md").write_text("work\n")
    setup.git(repo, "add", "docs/A.md")
    setup.git(repo, "commit", "-qam", "work\n\nDoc-Level: docs/A.md major")
    if dropped:
        (repo / "docs/A.md").write_text("base\n")
        setup.git(repo, "commit", "-qam", "restore doc")
    setup.git(repo, "checkout", "-q", "main")
    team = cl.Team(manifest)
    (team.root / "zwt/a").mkdir(parents=True)

    cl.cmd_squash(team, SimpleNamespace(zone="a", message="m"))

    message = setup.git(repo, "for-each-ref", "--format=%(contents)", "refs/wuji/squash/a").stdout
    if dropped:
        assert "Doc-Level: docs/A.md major" not in message.splitlines()
    else:
        assert "Doc-Level: docs/A.md major" in message.splitlines()
        assert "Wuji-Zone: a" in message.splitlines()
        assert any(line.startswith("Wuji-Squash-Of: ") for line in message.splitlines())


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
