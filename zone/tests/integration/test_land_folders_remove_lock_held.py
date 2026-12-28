# codechi:test zit
import json
import os
import shutil
import socket
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.folders.cut import wo_cut_folder
from dan.landing.folders.remove import cmd_folder_remove
from dan.paths.wuji import ccwuji_binary
from dan.program.landing import open_landing
from dan.program.wujiflow import workflow


@pytest.mark.parametrize("drop,reason", [(False, None), (True, "test")], ids=["keep", "drop"])
def test_folder_remove_waits_for_held_join_lock(tmp_path, monkeypatch, capsys, drop, reason):
    binary = shutil.which(ccwuji_binary(os.path.expanduser, os.path.exists))
    if binary is None:
        pytest.skip("ccwuji is unavailable at the path used by the Wuji port")
    home = tmp_path / "home"
    local_bin = home / ".local/bin"
    local_bin.mkdir(parents=True)
    (local_bin / "ccwuji").symlink_to(binary)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", "CCDAN_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    repo = tmp_path / "repo"
    (repo / "app").mkdir(parents=True)
    (repo / "app/file").write_text("base\n")
    (repo / "Makefile").write_text("clean:\n\t@true\n")
    (repo / ".gitignore").write_text(".ccting/\n")
    for args in (("init", "-b", "main"), ("config", "user.name", "Test"),
                 ("config", "user.email", "test@example.invalid"), ("add", "."),
                 ("commit", "-m", "base"), ("branch", "integration")):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path))}\n'
                        'base = "main"\n[land]\nenabled = true\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    ports.history = workflow(proc=ports.proc, files=ports.files, clock=ports.clock, binary=binary)
    team = ports.team(manifest)
    find_tool = ports.find_tool
    ports.find_tool = lambda name: (None, ()) if name == "ccting" else find_tool(name)
    folder = wo_cut_folder(ports, team, "app", "LOCK", None)
    config = repo / ".git/wuji/config.json"
    assert config.exists()
    data = json.loads(config.read_text())
    data["join_wait_seconds"] = 0
    config.write_text(json.dumps(data))
    live = team.wo_file("LOCK")
    retired = live.with_suffix(".retired.json")
    lock = repo / ".git/wuji/locks/join-app.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    holder = subprocess.Popen(["sleep", "600"])
    sleeps = []
    try:
        contents = (f"pid={holder.pid}\nhost={socket.gethostname().split('.')[0]}\n"
                    f"key=join-app-held-by-test\nsince={int(time.time())}\n")
        lock.write_text(contents)

        def release_on_second_sleep(seconds):
            sleeps.append(seconds)
            assert holder.poll() is None
            assert folder.exists()
            assert live.exists()
            assert not retired.exists()
            assert lock.read_text() == contents
            if len(sleeps) == 2:
                holder.kill()
                holder.wait()
                lock.unlink()

        monkeypatch.setattr(ports.clock, "sleep", release_on_second_sleep)
        cmd_folder_remove(ports, team, SimpleNamespace(wo="LOCK", drop=drop, force=False, reason=reason))
        assert not lock.exists()
        assert not folder.exists()
        assert not live.exists()
        assert retired.exists()
        assert json.loads(retired.read_text())["removed_by"] == "folder-remove"
        assert sleeps == [5, 5]
        lines = [line for line in capsys.readouterr().err.splitlines()
                 if line.startswith("ccwuji folder: waiting for a held lock:")]
        assert len(lines) == 1
        assert "join-app.lock" in lines[0]
        assert f"pid {holder.pid}" in lines[0]
    finally:
        if holder.poll() is None:
            holder.kill()
        holder.wait()
        lock.unlink(missing_ok=True)
