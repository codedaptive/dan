"""Sweep real sparse jj zone folders while respecting their ZIT locks."""
import importlib
import os
from contextlib import nullcontext
from pathlib import Path
import subprocess
import time

import pytest


@pytest.mark.parametrize(("zone", "keep"), [("idle", False), ("zit-locked", True)])
def test_sweep_jj_zone_builds(runtime_codeteam, monkeypatch, tmp_path, zone, keep):
    home = tmp_path / "home"
    home.mkdir()
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "HERDR_", "GIT_", "JJ_")) or key == "SSH_AUTH_SOCK":
            monkeypatch.delenv(key)
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "test"\nemail = "test@example.invalid"\n')
    for key, value in {
        "HOME": str(home), "XDG_CONFIG_HOME": str(tmp_path / "xdg"), "JJ_CONFIG": str(config),
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_AUTHOR_DATE": str(int(time.time() - 5 * 3600)),
        "GIT_COMMITTER_DATE": str(int(time.time() - 5 * 3600)),
    }.items():
        monkeypatch.setenv(key, value)

    repo, root = tmp_path / "repo", tmp_path / "team"
    folder = root / "zwt" / zone
    folder.parent.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    (repo / "src").mkdir()
    (repo / "src" / "a.txt").write_text("seed\n")
    subprocess.run(["git", "-C", str(repo), "add", "src/a.txt"], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "gc.auto=0", "-c", "maintenance.auto=false",
                    "commit", "-q", "-m", "base"], check=True)
    subprocess.run(["/opt/homebrew/bin/jj", "git", "init", "--colocate"], cwd=repo, check=True)
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "share"))
    jj = importlib.import_module("codeteam_jj")
    jj.add_zone_folder(repo, folder, f"zwt-{zone}", "main", ["src"], config=config)

    build = folder / "cargo-target"
    obj = build / "debug" / "obj.o"
    obj.parent.mkdir(parents=True)
    obj.write_text("object")
    old = time.time() - 3 * 3600
    status = subprocess.run(["git", "-C", str(folder), "status", "--porcelain"],
                            check=True, capture_output=True, text=True).stdout.splitlines()
    for path in [folder / ".git", build, *build.rglob("*"),
                 *(folder / line[3:].split(" -> ")[-1].strip('"') for line in status if "D" not in line[:2])]:
        os.utime(path, (old, old), follow_symlinks=False)
    commit_time = subprocess.run(["git", "-C", str(folder), "log", "-1", "--format=%ct"],
                                 check=True, capture_output=True, text=True).stdout
    assert int(commit_time) < old, "jj zone folder has a fresh git HEAD commit"

    manifest = tmp_path / "team.toml"
    manifest.write_text(f'product = "p"\nrepo = "{repo}"\nbase = "main"\nworktree_root = "{root}"\n'
                        '[land]\nv55 = true\n')
    ct = runtime_codeteam
    team = ct.Team(str(manifest))
    monkeypatch.setattr(ct, "_CWDS", [])
    with jj.zit_lock(repo, f"zone/{zone}") if keep else nullcontext():
        ct.sweep_builds_and_units(team, {"lanes": {}}, dry_run=False, builds_only=True)
    assert folder.is_dir()
    assert build.exists() is keep
    if keep:
        assert obj.is_file()
