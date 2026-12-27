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
from dan.landing.folders import checked_zit_partners, zit, zones
from dan.landing.shared.commands import git
from dan.paths.env_prefix import env_prefix
from dan.paths.fault_log import fault_log_path
from dan.paths.wuji import ccwuji_binary
from dan.program.landing import open_landing
from dan.testing.landing_jobs import isolate


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, zones, "git")


@pytest.mark.parametrize("case", ["lock-held-then-released", "non-lock-refusal"])
def test_zit_records_pass_when_restore_is_retried_or_refused(tmp_path, monkeypatch, capsys, case):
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
    for zone in ("app", "web"):
        (repo / zone).mkdir(parents=True)
        (repo / zone / "file").write_text("base\n")
    for args in (("init", "-b", "main"), ("config", "user.name", "Test"),
                 ("config", "user.email", "test@example.invalid"), ("add", "."),
                 ("commit", "-m", "base"), ("branch", "integration")):
        subprocess.run(["git", *args], cwd=repo, check=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        '[land]\nenabled = true\nv55 = true\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n'
                        '[[lanes]]\nname = "web"\npath = "web"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    team = ports.team(manifest)
    team.m["heads_remote"] = "none"
    ports.history.wuji.initialize(repo, "main", "integration", {"app": ["app"], "web": ["web"]})
    folder = zones.existing_zone_folder(ports, team, "zit", "app")
    web = zones.existing_zone_folder(ports, team, "zit", "web")
    (web / "web/file").write_text("partner\n")
    subprocess.run(["git", "add", "web/file"], cwd=web, check=True)
    subprocess.run(["git", "commit", "-m", "partner"], cwd=web, check=True)
    monkeypatch.setattr(checked_zit_partners, "set_member", lambda *_: True)
    monkeypatch.setattr(checked_zit_partners, "zit_partners", lambda *_: ["web"])
    log = team.dir / "landed.log"
    lock = repo / ".git/wuji/locks/folders.lock"
    holder = subprocess.Popen(["sleep", "600"])
    tested = {}
    sleeps = []

    def passes():
        rows = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        return [row for row in rows if row.get("zit") == "zone/app" and row.get("passed") is True]

    def run(_ports, _team, path, zone, merge, **_kwargs):
        assert path == folder and zone == "app"
        tested["commit"] = merge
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

    monkeypatch.setattr(zit, "plain_zit_run", run)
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
            assert out.splitlines()[-2:] == [
                "zit app: PASS", f"zone-push app: no remote (heads_remote none); local close on {tested['tip']}"]
            rows = passes()
            assert len(rows) == 1
            assert (rows[0]["tip"], rows[0]["commit"]) == (tested["tip"], tested["commit"])
            assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=folder, text=True).strip() == tested["tip"]
        else:
            assert exit_code == 5
            assert "zit app: REFUSED: zone folder not brought back to its zone:" in out
            faults = fault_log_path(home).read_text().splitlines()
            assert len(faults) == 1
            assert str(folder) in faults[0] and "zone folder not brought back to its zone" in faults[0]
            rows = passes()
            assert len(rows) == 1
            assert (rows[0]["tip"], rows[0]["commit"]) == (tested["tip"], tested["commit"])
    finally:
        if holder.poll() is None:
            holder.kill()
        holder.wait()
        lock.unlink(missing_ok=True)
