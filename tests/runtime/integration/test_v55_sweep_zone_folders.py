"""The sweep clears idle v5.5 zone builds without disturbing active zones."""
import importlib
import os
from contextlib import ExitStack
from pathlib import Path
import subprocess
import time

import pytest


@pytest.mark.parametrize(
    ("zone", "keep"),
    [("idle", False), ("zit-locked", True), ("running-job", True), ("recently-touched", True)],
)
def test_sweep_zone_builds(runtime_codeteam, monkeypatch, tmp_path, zone, keep):
    home = tmp_path / "home"
    home.mkdir()
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "HERDR_", "GIT_")) or key == "SSH_AUTH_SOCK":
            monkeypatch.delenv(key)
    for key, value in {
        "HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_AUTHOR_DATE": str(int(time.time() - 5 * 3600)),
        "GIT_COMMITTER_DATE": str(int(time.time() - 5 * 3600)),
    }.items():
        monkeypatch.setenv(key, value)

    repo = tmp_path / "repo"
    root = tmp_path / "team"
    folder = root / "zwt" / zone
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "gc.auto=0", "-c", "maintenance.auto=false",
                    "commit", "-q", "--allow-empty", "-m", "base"], check=True)
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "-b", f"zone/{zone}",
                    str(folder), "main"], check=True)
    build = folder / "cargo-target"
    obj = build / "debug" / "obj.o"
    obj.parent.mkdir(parents=True)
    obj.write_text("object")
    old = time.time() - 3 * 3600
    os.utime(folder / ".git", (old, old))
    if zone != "recently-touched":
        for path in [build, *build.rglob("*")]:
            os.utime(path, (old, old), follow_symlinks=False)

    manifest = tmp_path / "team.toml"
    manifest.write_text(f'product = "p"\nrepo = "{repo}"\nbase = "main"\nworktree_root = "{root}"\n'
                        '[land]\nv55 = true\nhistory = "ccwuji"\n')
    # The ZIT lock reads the team's history from CODETEAM_MANIFEST: under ccwuji its lock sits in .git.
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    ct = runtime_codeteam
    team = ct.Team(str(manifest))
    monkeypatch.setattr(ct, "_CWDS", None if zone == "running-job" else [])
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "share"))
    jj = importlib.import_module("codeteam_jj")
    with ExitStack() as stack:
        if zone == "zit-locked":
            stack.enter_context(jj.zit_lock(repo, f"zone/{zone}"))
        if zone == "running-job":
            process = subprocess.Popen(["sleep", "60"], cwd=folder)
            stack.callback(process.wait)
            stack.callback(process.terminate)
        ct.sweep_builds_and_units(team, {"lanes": {}}, dry_run=False, builds_only=True)
    assert folder.is_dir()
    assert build.exists() is keep
    if keep:
        assert obj.is_file()
