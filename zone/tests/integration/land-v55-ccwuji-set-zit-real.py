"""G4 on a landing set through the installed ccwuji in a scratch repository."""
import importlib
import json
import os
import shutil
from types import SimpleNamespace

import pytest


setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_ccwuji_set_zit_real", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("expected_present", [pytest.param(True, id="partner-present-then-back")])
def test_cmd_zit_set_ccwuji_real(ccwuji_sandbox, tmp_path, monkeypatch, capsys, expected_present):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app", "web"], ["integration", "zone/app", "zone/web"])
    monkeypatch.chdir(repo)
    receipts = repo / "validation/jin"
    receipts.mkdir(parents=True)
    (receipts / "old.json").write_text("old receipt\n")
    (repo / "jin.toml").write_text("")
    command(repo, "git", "add", "validation/jin/old.json", "jin.toml")
    command(repo, "git", "commit", "-m", "seed receipts")
    base = command(repo, "git", "rev-parse", "HEAD")
    command(repo, "git", "update-ref", "refs/heads/zone/app", base)
    command(repo, "git", "update-ref", "refs/heads/zone/web", base)
    command(repo, "git", "checkout", "zone/web")
    (repo / "web/partner.txt").write_text("partner work\n")
    command(repo, "git", "add", "web/partner.txt")
    command(repo, "git", "commit", "-m", "partner work")
    web_tip = command(repo, "git", "rev-parse", "zone/web")
    command(repo, "git", "checkout", "main")
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "app=app,validation/jin", "--zone", "web=web", "--root-file", "jin.toml",
           "--require-none", "--actor", "codeteam-land")
    root = tmp_path / "team"
    (root / "zwt").mkdir(parents=True)
    folder = root / "zwt/app"
    ccwuji(repo, "folder", "zone", "app", str(folder), "--actor", "codeteam-land")
    own_paths = command(folder, "git", "sparse-checkout", "list").splitlines()
    assert not (folder / "web/partner.txt").exists()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\nroot_files = ["jin.toml"]\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n'
                        '[[lanes]]\nname = "web"\npath = "web"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    (team.dir / cl.SETS_FILE).write_text(json.dumps({"bundle": {"members": [
        {"zone": "app", "wo": "a"}, {"zone": "web", "wo": "w"}]}}))
    seen = []

    def run_checks(team, checked_folder, zone, fresh):
        assert checked_folder == folder and zone == "app"
        seen.append((folder / "web/partner.txt").exists())
        (folder / "validation/jin/new.json").write_text("new receipt\n")
        return 0

    monkeypatch.setattr(cl, "ccjin_zit", run_checks)
    exit_code = 0
    try:
        cl.cmd_zit(team, SimpleNamespace(zone="app", fresh=False))
    except SystemExit as error:
        exit_code = error.code
    assert exit_code == 0
    assert "zit app: PASS" in capsys.readouterr().out
    assert seen == [expected_present]
    assert not (folder / "web/partner.txt").exists()
    assert command(folder, "git", "sparse-checkout", "list").splitlines() == own_paths
    assert command(folder, "git", "branch", "--show-current") == "zone/app"
    assert "web/partner.txt" not in command(repo, "git", "ls-tree", "-r", "--name-only", "zone/app").splitlines()
    assert command(repo, "git", "rev-parse", "zone/web") == web_tip


@pytest.mark.parametrize("missing", [pytest.param("missing.py", id="missing-own-widen-for-run")])
def test_zit_widen_missing_own(ccwuji_sandbox, tmp_path, monkeypatch, capsys, missing):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj.wuji, "binary", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app"], ["integration", "zone/app"])
    (repo / "jin.toml").write_text("")
    command(repo, "git", "add", "jin.toml")
    command(repo, "git", "commit", "-m", "seed checks")
    commit = command(repo, "git", "rev-parse", "HEAD")
    command(repo, "git", "update-ref", "refs/heads/zone/app", commit)
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "app=app", "--root-file", "jin.toml", "--require-none", "--actor", "codeteam-land")
    folder = tmp_path / "zwt/app"
    folder.parent.mkdir()
    ccwuji(repo, "folder", "zone", "app", str(folder), "--actor", "codeteam-land")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\nroot_files = ["jin.toml"]\n'
                        f'[[lanes]]\nname = "app"\npath = "app"\nowns = ["app", "{missing}"]\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    cl.cmd_zit(team, SimpleNamespace(zone="app", fresh=False))
    output = capsys.readouterr()
    assert "zit app: PASS" in output.out
    assert (folder / "app/file").exists()
    assert any(all(token in line for token in ("app", missing, commit)) for line in output.err.splitlines())


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
