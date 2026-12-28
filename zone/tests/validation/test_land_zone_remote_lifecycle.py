# codechi:test zit
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from dan.paths.wuji import ccwuji_binary
from dan.program.landing import open_landing


@pytest.mark.parametrize("case", ["failed-push-recovery", "replay", "checkpoint", "failed-join-recovery"])
def test_zone_remote_lifecycle(tmp_path, monkeypatch, case):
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
    def git(folder, *args, input=None):
        result = subprocess.run(["git", "-C", str(folder), *args], input=input, text=True,
                                capture_output=True, check=True)
        return result.stdout.strip()
    root = Path(__file__).resolve().parents[3]
    repo = tmp_path / "repo"
    (repo / "app").mkdir(parents=True)
    (repo / "app/file").write_text("base\n")
    (repo / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n")
    for args in (("init", "-b", "main"), ("config", "user.name", "Test"),
                 ("config", "user.email", "test@example.invalid"), ("add", "."), ("commit", "-m", "base"),
                 ("branch", "integration")):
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
    def land(*args, cwd=repo):
        return subprocess.run([str(root / "bin/codeteam-land"), str(manifest), *args], cwd=cwd,
                              text=True, capture_output=True)
    def passed(result):
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout
    zone_ref = "refs/heads/zone/2.x/app"
    checkpoint_prefix = "refs/heads/checkpoint/2.x/app/"
    requests = ("LIFECYCLE-A",) if case in ("replay", "checkpoint") else ("LIFECYCLE-A", "LIFECYCLE-B")
    for name in requests:
        passed(land("wo-cut", "app", name, "--goal", "Change app", "--done", "Change is joined"))
        folder = tmp_path / "wo/app" / name
        record = tmp_path / "land/wo" / f"{name}.json"
        (folder / "app/file").write_text(f"{name}\n")
        ports.history.wuji.save(folder, ("app/file",), name)
        if case == "failed-join-recovery" and name == requests[0]:
            refused = land("join", name)
            assert refused.returncode != 0, refused.stdout + refused.stderr
            assert folder.is_dir() and record.is_file()
            assert "joined" not in json.loads(record.read_text())
            assert git(remote, "for-each-ref", "--format=%(refname)", zone_ref) == ""
        passed(land("tool-check", "--wo", name, "app", cwd=folder))
        passed(land("join", name))
        assert folder.is_dir() and json.loads(record.read_text())["joined"]
    commit = git(repo, "rev-parse", "refs/heads/zone/app")
    replay_ref = "refs/heads/zone-replay/2.x/app/" + git(repo, "merge-base", "--all", commit, "main").splitlines()[0]
    artifacts = []
    for name in requests:
        folder = tmp_path / "wo/app" / name
        for suffix in ("cargo-target/build", ".build/scratch"):
            artifact = folder / suffix
            artifact.parent.mkdir(parents=True, exist_ok=True)
            artifact.write_text(name)
            artifacts.append(artifact)
        copy = tmp_path / "wo/app" / f"agent-{name}-coder"
        passed(land("wo-cut", "app", copy.name, "--staff-as-orc"))
        assert (tmp_path / "land/wo" / f"{copy.name}.json").is_file()
        assert git(copy, "rev-parse", "HEAD") == commit
        artifacts.append(copy)
        for target in (folder, copy):
            for suffix in ("app/__pycache__/x.pyc", ".pytest_cache/v"):
                cache = target / suffix
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_text(name)
                artifacts.append(cache)
    unrelated = tmp_path / "wo/app/agent-unrelated"
    unrelated.mkdir()
    (unrelated / "work").write_text("unlanded work\n")
    previous, old_checkpoint = None, checkpoint_prefix + "20000101T000000Z-000000000000"
    if case in ("replay", "checkpoint"):
        tree = git(remote, "mktree", input="")
        previous = git(remote, "commit-tree", tree, "-m", "independent remote history")
        git(remote, "update-ref", zone_ref, previous)
        git(remote, "update-ref", old_checkpoint, previous)
        if case == "checkpoint":
            git(remote, "update-ref", replay_ref, previous)
    if case == "failed-push-recovery":
        hook = remote / "hooks/pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        failed = land("zit", "app")
        assert failed.returncode == 7, failed.stdout + failed.stderr
        assert "zit app: PASS" in failed.stdout
        assert git(remote, "for-each-ref", "--format=%(refname)", zone_ref) == ""
        for name in requests:
            assert (tmp_path / "wo/app" / name).is_dir()
            assert json.loads((tmp_path / "land/wo" / f"{name}.json").read_text())["joined"]
            assert (tmp_path / "land/wo" / f"agent-{name}-coder.json").is_file()
        assert all(path.exists() for path in artifacts)
        assert len(git(repo, "branch", "--list", "req/app/*").splitlines()) == 2 * len(requests)
        assert (unrelated / "work").read_text() == "unlanded work\n"
        hook.unlink()
    output = passed(land("zit", "app"))
    assert "zit app: PASS" in output
    if case != "failed-push-recovery":
        assert "no zone integration tests" in output
    if case in ("replay", "checkpoint"):
        assert git(remote, "rev-parse", zone_ref) == previous
        assert git(remote, "rev-parse", old_checkpoint) == previous
        refs = git(remote, "for-each-ref", "--format=%(refname)", checkpoint_prefix).splitlines()
        if case == "replay":
            assert refs == [old_checkpoint]
            landed_ref = replay_ref
        else:
            assert git(remote, "rev-parse", replay_ref) == previous
            new_refs = [ref for ref in refs if ref != old_checkpoint]
            assert len(new_refs) == 1
            landed_ref = new_refs[0]
            assert re.fullmatch(re.escape(checkpoint_prefix) + r"\d{8}T\d{6}Z-" + commit[:12], landed_ref)
    else:
        landed_ref = zone_ref
    assert git(remote, "rev-parse", landed_ref) == commit
    for name in requests:
        live = tmp_path / "land/wo" / f"{name}.json"
        retired = live.with_suffix(".retired.json")
        copy_live = tmp_path / "land/wo" / f"agent-{name}-coder.json"
        copy_retired = copy_live.with_suffix(".retired.json")
        assert not any(path.exists() for path in (live, retired, copy_live, copy_retired))
        assert not (tmp_path / "wo/app" / name).exists()
        assert not list((tmp_path / "wo").rglob(f"*{name}*"))
        assert not list((tmp_path / "land").rglob(f"*{name}*"))
    assert not any(path.exists() for path in artifacts)
    assert (unrelated / "work").read_text() == "unlanded work\n"
    assert git(repo, "branch", "--list", "req/app/*") == ""
    rows = [json.loads(line) for line in (tmp_path / "land/landed.log").read_text().splitlines()]
    assert any(row.get("landed") and row.get("zone") == "app" and row.get("commit") == commit
               and row.get("ref") == landed_ref and row.get("sha") == commit for row in rows)
