# codechi:test zit
import os
import shutil
import socket
import subprocess
import time
from pathlib import Path
from unittest.mock import Mock

import pytest
from dan.landing.folders import zit, zones
from dan.landing.folders.restore_zone_folder import restore_zone_folder
from dan.landing.shared.commands import git
from dan.model.errors import JjError
from dan.paths.env_prefix import env_prefix
from dan.paths.fault_log import fault_log_path
from dan.paths.wuji import ccwuji_binary
from dan.program.landing import open_landing
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


@pytest.mark.parametrize("case", ["busy", "oplog-held", "join-held", "refused", "other-lock", "non-json", "value-error",
                                  "oplog-failed", "git-failed"])
def test_ccwuji_folder_retry(monkeypatch, capsys, case):
    error = ValueError("bad value") if case == "value-error" else JjError("folder busy")
    if case != "value-error":
        error.answer = None if case == "non-json" else {
            "verb": "folder", "ok": False,
            "outcome": "busy", "exit": 4,
            "lines": ["ref moved" if case in ("refused", "other-lock") else
                      "the lock /repo/.git/wuji/locks/join-app.lock is held by pid 4242 on host h; nothing ran"
                      if case == "join-held" else
                      "the lock /repo/.git/wuji/locks/oplog.lock is held by pid 4242 on mac "
                      "for op K since 1 (unix seconds); nothing ran" if case == "oplog-held" else
                      "the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242 on mac"]}
    if case in ("oplog-failed", "git-failed"):
        error.answer = {"outcome": "failed", "exit": 5, "lines": [
            "the op log's lock: /repo/.git/wuji/locks/oplog.lock is held by pid 4242 on mac "
            "for op K since 1 (unix seconds)" if case == "oplog-failed" else "git could not be run"]}
    waiting = case in ("busy", "oplog-held", "join-held", "oplog-failed")
    refusals = 1 if case == "join-held" else 2
    attempt = Mock(side_effect=[error] * refusals + ["made"] if waiting else [error])
    ports = folder_case()
    sleep = Mock(wraps=ports.clock.sleep)
    monkeypatch.setattr(ports.clock, "sleep", sleep)

    if waiting:
        try:
            result = zones.ccwuji_folder_retry(ports, attempt, "request folder")
        except JjError as exc:
            result = exc
        assert result == "made"
        assert attempt.call_count == refusals + 1 and sleep.call_count == refusals
        assert ports.clock.monotonic() == refusals * 2
        lines = capsys.readouterr().err.splitlines()
        assert len(lines) == 1 and "request folder" in lines[0] and "pid 4242" in lines[0]
        lock = "join-app.lock" if case == "join-held" else (
            "oplog.lock" if case in ("oplog-held", "oplog-failed") else "folders.lock")
        assert lock in lines[0]
    else:
        with pytest.raises(type(error)) as raised:
            zones.ccwuji_folder_retry(ports, attempt, "request folder")
        assert raised.value is error
        assert attempt.call_count == 1 and sleep.call_count == 0
        assert capsys.readouterr().err == ""


@pytest.mark.parametrize("deadline", [1800, 0], ids=["waits-then-restores", "past-deadline"])
def test_restore_zone_folder_real_ccwuji(tmp_path, monkeypatch, capsys, deadline):
    monkeypatch.setattr(zones, "git", git)
    binary = shutil.which(ccwuji_binary(os.path.expanduser))
    if binary is None:
        pytest.skip("ccwuji is unavailable at the path used by the Wuji port")
    home = tmp_path / "home"
    local_bin = home / ".local/bin"
    local_bin.mkdir(parents=True)
    (local_bin / "ccwuji").symlink_to(binary)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    repo = tmp_path / "repo"
    (repo / "app").mkdir(parents=True)
    (repo / "app/file").touch()
    for args in (("init", "-b", "main"), ("config", "user.name", "Test"),
                 ("config", "user.email", "test@example.invalid"), ("add", "app"),
                 ("commit", "-m", "base"), ("branch", "integration")):
        subprocess.run(["git", *args], cwd=repo, check=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        f'[land]\nenabled = true\nv55 = true\nlock_wait_deadline_s = {deadline}\n'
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
        assert restore_zone_folder(ports, team, folder, "app", {zit._refresh_back: refused.value},
                                   deadline=float(deadline)) is None
        assert len(sleeps) == 2
        lines = [line for line in capsys.readouterr().err.splitlines()
                 if line.startswith("zit app: waiting for ccwuji's lock:")]
        assert len(lines) == 1
        assert "folders.lock" in lines[0] and f"pid {holder.pid}" in lines[0]
        log = fault_log_path(home)
        if deadline == 1800:
            assert not log.exists()
        else:
            lines = log.read_text().splitlines()
            assert len(lines) == 1
            assert "folders.lock" in lines[0] and f"pid {holder.pid}" in lines[0]
    finally:
        if holder.poll() is None:
            holder.kill()
        holder.wait()
        lock.unlink(missing_ok=True)


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, zones, 'git')
