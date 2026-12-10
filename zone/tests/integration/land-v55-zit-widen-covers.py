"""G4 widens the zone folder by its checks' covers for the run and narrows it after."""
import importlib
import json
import os
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

import pytest


setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_zit_widen_covers", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("observe_lock", [False, True], ids=["covers", "no-folder-call-in-run"])
def test_zit_widen_covers(ccwuji_sandbox, tmp_path, monkeypatch, observe_lock):
    if cl.find_tool("ccjin")[0] is None:
        pytest.skip("ccjin not found")
    _, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app"], ["integration", "zone/app"])
    monkeypatch.chdir(repo)
    (repo / "shared").mkdir()
    (repo / "shared/s.txt").write_text("shared\n")
    (repo / "jin.toml").write_text('[[check]]\nid = "unit"\nkind = "command"\nlevel = "unit"\n'
                                   'run = "true"\ncovers = ["app", "shared"]\n')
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
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    seen = []
    log = tmp_path / "calls.jsonl"
    if observe_lock:
        monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]))
        from zone_tool.ccjin_widen_call import ccjin_widen_call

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

    def run_checks(team, checked_folder, zone):
        seen.append((checked_folder / "shared/s.txt").exists())
        if observe_lock:
            def call(root, words):
                if words == ["checks"]:
                    return {"checks": [{"id": "unit", "covers": ["app", "shared"]}]}
                return {"exit": 0}

            with log.open("a") as out:
                out.write(json.dumps({"event": "run-start"}) + "\n")
            result = ccjin_widen_call(call, checked_folder)(checked_folder, ["run", "unit"])
            with log.open("a") as out:
                out.write(json.dumps({"event": "run-end"}) + "\n")
            return result["exit"]
        return 0

    monkeypatch.setattr(cl, "ccjin_zit", run_checks)
    cl.cmd_zit(team, SimpleNamespace(zone="app"))

    assert seen == [True]
    assert not (folder / "shared/s.txt").exists()
    if observe_lock:
        entries = [json.loads(line) for line in log.read_text().splitlines()]
        start = next(i for i, entry in enumerate(entries) if entry.get("event") == "run-start")
        narrow = next(i for i, entry in enumerate(entries) if entry.get("args", [])[:2] == ["folder", "narrow"])
        assert entries[narrow]["free"] is True
        assert not [entry for entry in entries[start:narrow]
                    if entry.get("args", [])[:1] in (["folder"], ["need"])]

