"""G4 widens the zone folder by its checks' covers for the run and narrows it after."""
import importlib
import json
import os
import shutil
import sys
from types import SimpleNamespace

import pytest


setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_zit_widen_covers", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("observe_lock", [False, True], ids=["covers", "no-folder-call-in-run"])
def test_zit_widen_covers(ccwuji_sandbox, tmp_path, monkeypatch, capsys, observe_lock):
    if cl.find_tool("ccjin")[0] is None:
        pytest.skip("ccjin not found")
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app"], ["integration", "zone/app"])
    monkeypatch.chdir(repo)
    (repo / "shared").mkdir()
    (repo / "shared/s.txt").write_text("shared\n")
    (repo / "jin.toml").write_text('[[check]]\nid = "unit"\nkind = "command"\nlevel = "unit"\n'
                                   'run = "true"\ncovers = ["app", "shared"]\n'
                                   '[[check]]\nid = "app-zone"\nkind = "command"\nlevel = "zone"\n'
                                   'run = ["test", "-f", "shared/s.txt"]\ncovers = ["app", "shared"]\n')
    command(repo, "git", "add", "shared/s.txt", "jin.toml")
    command(repo, "git", "commit", "-m", "add check and shared file")
    command(repo, "git", "update-ref", "refs/heads/zone/app", "HEAD")
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "app=app,validation/jin", "--root-file", "jin.toml", "--require-none", "--actor", "codeteam-land")
    root = tmp_path / "team"
    (root / "zwt").mkdir(parents=True)
    folder = root / "zwt/app"
    ccwuji(repo, "folder", "zone", "app", str(folder), "--actor", "codeteam-land")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\nroot_files = ["jin.toml"]\n'
                        '[[lanes]]\nname = "app"\npath = "app"\njin_checks = { zone = ["app-zone"] }\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    seen = []
    log = tmp_path / "calls.jsonl"
    if observe_lock:
        zit_lock = cl.codeteam_jj._zone_file(repo, cl.codeteam_jj.ZIT_LOCK_PREFIX, "zone/app", ".lock")
        wrapper = tmp_path / "ccwuji-wrapper"
        wrapper.write_text(
            f"#!{sys.executable}\n"
            "import fcntl, json, os, sys\n"
            f"lock = open({str(zit_lock)!r}, 'a')\n"
            "try:\n"
            "    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)\n"
            "    free = True\n"
            "except BlockingIOError:\n"
            "    free = False\n"
            f"with open({str(log)!r}, 'a') as out:\n"
            "    out.write(json.dumps({'args': sys.argv[1:], 'free': free}) + '\\n')\n"
            "lock.close()\n"
            f"os.execv({shutil.which('ccwuji')!r}, [{shutil.which('ccwuji')!r}, *sys.argv[1:]])\n"
        )
        wrapper.chmod(0o755)
        monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", str(wrapper))

    if not observe_lock:
        def run_checks(team, checked_folder, zone, fresh):
            seen.append((checked_folder / "shared/s.txt").exists())
            return 0

        monkeypatch.setattr(cl, "ccjin_zit", run_checks)
    assert cl.cmd_zit(team, SimpleNamespace(zone="app", fresh=False)) is None
    output = capsys.readouterr().out
    assert "zit app: PASS" in output
    assert not (folder / "shared/s.txt").exists()
    if observe_lock:
        assert "app-zone" in output
        entries = [json.loads(line) for line in log.read_text().splitlines()]
        widen = max(i for i, entry in enumerate(entries) if entry["args"][:2] == ["folder", "widen"])
        narrow = next(i for i, entry in enumerate(entries) if entry["args"][:2] == ["folder", "narrow"])
        verbs = [entry["args"][:2] for entry in entries]
        assert not [verb for verb in verbs[widen + 1:narrow] if verb[0] in ("folder", "need")], verbs
        assert entries[narrow]["free"] is False
    else:
        assert seen == [True]

