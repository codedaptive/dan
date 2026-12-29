# codechi:test zit
import json
import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.folders import validation, zit
from dan.paths.wuji import ccwuji_binary
from dan.program.landing import open_landing


def test_join_during_zit_runs_again_on_new_tip(tmp_path, monkeypatch, capsys):
    binary = shutil.which(ccwuji_binary(os.path.expanduser, os.path.exists))
    if binary is None:
        pytest.fail("ccwuji is unavailable at the path used by the Wuji port")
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
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.invalid")

    def git(folder, *args):
        return subprocess.run(["git", "-C", str(folder), *args], text=True,
                              capture_output=True, check=True).stdout.strip()

    root = Path(__file__).resolve().parents[3]
    repo = tmp_path / "repo"
    (repo / "app").mkdir(parents=True)
    (repo / "app/file").write_text("base\n")
    (repo / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n")
    for args in (("init", "-b", "main"), ("config", "user.name", "Test"),
                 ("config", "user.email", "test@example.invalid"), ("add", "."),
                 ("commit", "-m", "base"), ("branch", "integration")):
        git(repo, *args)
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "--bare", str(remote))
    git(tmp_path, "init", "--bare", str(tmp_path / "origin.git"))
    git(repo, "remote", "add", "origin", str(tmp_path / "origin.git"))
    manifest = tmp_path / "team.toml"
    check = ["/usr/bin/printf", '{"exit":0,"findings":[]}']
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path))}\n'
                        f'base = "main"\n[land]\nenabled = true\nzone_remote = {json.dumps(str(remote))}\n'
                        f'check_command = {json.dumps(check)}\n[[lanes]]\nname = "app"\npath = "."\nowns = ["app"]\n')
    ports = open_landing(root / "bin")
    team = ports.team(manifest)

    def land(*args, cwd=repo, timeout=None):
        return subprocess.run([str(root / "bin/codeteam-land"), str(manifest), *args], cwd=cwd,
                              text=True, capture_output=True, timeout=timeout)

    def passed(result):
        assert result.returncode == 0, result.stdout + result.stderr

    for name, content in (("REQUEST-A", "A\n"), ("REQUEST-B", "B\n")):
        passed(land("wo-cut", "app", name, "--goal", "Change app", "--done", "Change is joined"))
        request = tmp_path / "wo/app" / name
        (request / "app/file").write_text(content)
        ports.history.wuji.save(request, ("app/file",), name)
        passed(land("tool-check", "--wo", name, "app", cwd=request))
        if name == "REQUEST-A":
            passed(land("join", name))
            start_tip = git(repo, "rev-parse", "refs/heads/zone/app")
        else:
            request_tip = git(request, "rev-parse", "HEAD")

    calls = []

    def run(_ports, _team, folder, zone):
        assert zone == "app"
        calls.append((git(folder, "rev-parse", "HEAD"), (folder / "app/file").read_text()))
        if len(calls) == 1:
            try:
                result = land("join", "REQUEST-B", timeout=120)
            except subprocess.TimeoutExpired as exc:
                raise AssertionError("join waited for the running ZIT") from exc
            passed(result)
            assert git(repo, "rev-parse", "refs/heads/zone/app") == request_tip
            assert (folder / "app/file").read_text() == "A\n"
        return True

    monkeypatch.setattr(validation, "zit_passes", run)
    exit_code = None
    try:
        zit.cmd_zit(ports, team, SimpleNamespace(zone="app", fresh=False))
    except SystemExit as exc:
        exit_code = exc.code
    assert calls == [(start_tip, "A\n"), (request_tip, "B\n")]
    assert exit_code in (None, 0)
    assert "zit app: PASS" in capsys.readouterr().out.splitlines()
    assert git(remote, "rev-parse", "refs/heads/zone/2.x/app") == request_tip
