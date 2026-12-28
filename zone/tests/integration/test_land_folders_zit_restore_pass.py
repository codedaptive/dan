# codechi:test zit
import os
import shutil
import socket
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.folders import validation, zit, zones
from dan.paths.wuji import ccwuji_binary
from dan.program.landing import open_landing


@pytest.mark.parametrize("case", ["lock-held-then-released", "non-lock-refusal"])
def test_zit_restore_waits_then_passes_or_refuses_after_green_tests(tmp_path, monkeypatch, capsys, case):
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
    for zone in ("app", "web"):
        (repo / zone).mkdir(parents=True)
        (repo / zone / "file").write_text("base\n")
    for args in (("init", "-b", "main"), ("config", "user.name", "Test"),
                 ("config", "user.email", "test@example.invalid"), ("add", "."),
                 ("commit", "-m", "base"), ("branch", "integration")):
        subprocess.run(["git", *args], cwd=repo, check=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        '[land]\nenabled = true\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n'
                        '[[lanes]]\nname = "web"\npath = "web"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    team = ports.team(manifest)
    ports.history.wuji.initialize(repo, "main", "integration", {"app": ["app"], "web": ["web"]})
    folder = zones.existing_zone_folder(ports, team, "zit", "app")
    web = zones.existing_zone_folder(ports, team, "zit", "web")
    (web / "web/file").write_text("partner\n")
    subprocess.run(["git", "add", "web/file"], cwd=web, check=True)
    subprocess.run(["git", "commit", "-m", "partner"], cwd=web, check=True)
    monkeypatch.setattr(ports, "zone_set", lambda *_: {"members": [{"zone": "app"}, {"zone": "web"}]})
    lock = repo / ".git/wuji/locks/folders.lock"
    holder = subprocess.Popen(["sleep", "600"])
    tested = {}
    sleeps = []

    def run(_ports, _team, path, zone):
        assert path == folder and zone == "app"
        tested["tip"] = subprocess.check_output(["git", "rev-parse", "zone/app"], cwd=folder, text=True).strip()
        assert (folder / "web/file").read_text() == "partner\n"
        if case == "lock-held-then-released":
            lock.write_text(f"pid={holder.pid}\nhost={socket.gethostname().split('.')[0]}\n"
                            f"key=folders:zone-paths:{folder}\nsince={int(time.time())}\n")
        else:
            (folder / "web/file").write_text("uncommitted change\n")
        return True

    def release(seconds):
        sleeps.append(seconds)
        holder.kill()
        holder.wait()
        lock.unlink()

    monkeypatch.setattr(validation, "zit_passes", run)
    monkeypatch.setattr(ports.clock, "sleep", release)
    try:
        exit_code = None
        try:
            zit.cmd_zit(ports, team, SimpleNamespace(zone="app", fresh=False))
        except SystemExit as exc:
            exit_code = exc.code
        out = capsys.readouterr().out
        if case == "lock-held-then-released":
            assert exit_code is None
            assert sleeps == [2]
            assert out.rstrip().endswith("zit app: PASS")
            assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=folder, text=True).strip() == tested["tip"]
        else:
            assert exit_code == 5
            assert "zit app: REFUSED: zone folder not brought back to its zone:" in out
    finally:
        if holder.poll() is None:
            holder.kill()
        holder.wait()
        lock.unlink(missing_ok=True)
