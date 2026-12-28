# codechi:test zit
import os
import shutil
import socket
import subprocess
import time
from pathlib import Path

import pytest

from dan.landing.folders import zit, zones
from dan.landing.folders.restore_zone_folder import restore_zone_folder
from dan.model.errors import JjError
from dan.paths.fault_log import fault_log_path
from dan.paths.wuji import ccwuji_binary
from dan.program.landing import open_landing


@pytest.mark.parametrize("deadline", [1800, 0], ids=["waits-then-restores", "past-deadline"])
def test_restore_zone_folder_real_ccwuji(tmp_path, monkeypatch, capsys, deadline):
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
        if key.startswith(("GIT_", "CODETEAM_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_SSH_COMMAND", "ssh")
    repo = tmp_path / "repo"
    (repo / "app").mkdir(parents=True)
    (repo / "app/file").touch()
    for args in (("init", "-b", "main"), ("config", "user.name", "Test"),
                 ("config", "user.email", "test@example.invalid"), ("add", "app"),
                 ("commit", "-m", "base"), ("branch", "integration")):
        subprocess.run(["git", *args], cwd=repo, check=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        f'[land]\nenabled = true\nlock_wait_deadline_s = {deadline}\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    team = ports.team(manifest)
    ports.history.wuji.initialize(repo, "main", "integration", {"app": ["app"]})
    folder = zones.existing_zone_folder(ports, team, "zit", "app")
    lock = repo / ".git/wuji/locks/folders.lock"
    holder = subprocess.Popen(["sleep", "600"])
    sleeps = []
    try:
        lock.write_text(f"pid={holder.pid}\nhost={socket.gethostname().split('.')[0]}\n"
                        f"key=folders:zone-paths:{folder}\nsince={int(time.time())}\n")
        with pytest.raises(JjError) as refused:
            zit._refresh_back(ports, folder)

        def release_on_second_sleep(seconds):
            sleeps.append(seconds)
            if len(sleeps) == 2:
                holder.kill()
                holder.wait()
                lock.unlink()

        monkeypatch.setattr(ports.clock, "sleep", release_on_second_sleep)
        assert restore_zone_folder(ports, team, folder, "app", {zit._refresh_back: refused.value}) is None
        assert len(sleeps) == 2
        lines = [line for line in capsys.readouterr().err.splitlines()
                 if line.startswith("zit app: waiting for ccwuji's lock:")]
        assert len(lines) == 1
        assert "folders.lock" in lines[0] and f"pid {holder.pid}" in lines[0]
        log = fault_log_path(home)
        if deadline == 1800:
            assert not log.exists()
        else:
            lines = log.read_text().splitlines() if log.exists() else []
            assert len(lines) == 1
            assert f"folders.lock is held by pid {holder.pid}" in lines[0]
    finally:
        if holder.poll() is None:
            holder.kill()
        holder.wait()
        lock.unlink(missing_ok=True)
