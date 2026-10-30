"""rr.warm: warm builds.

A warm template is a clone and a CARGO_HOME saved after one pre-run of the zone's tests (prerun_save); a later run
restores the template at the same paths it was built at (restore) so the build output stays valid, resets the
tracked files to HEAD, and refuses a template made for another case or commit. stable_root gives the fixed
per-case run root those same paths need. Fixtures are tiny: a `git init` repo in tmp_path and a stub argv in place
of the make command; nothing here builds, clones a real repo or runs a model.
"""
import json
import os
import secrets
import shutil
import subprocess
from pathlib import Path

import pytest

from rr import setup as S
from rr import timecap as T
from rr import warm as W

# Git with no user or system config, so a hook or fsmonitor from Bob's config cannot run in the fixture.
GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
# A fixed mtime for the untracked build output; cp -p must carry it into the restored clone.
OUT_MTIME = 1_700_000_000


def git(repo, *args) -> str:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(repo), *args],
                          env=GIT_ENV, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def template(tmp_path):
    """template/clone with a.txt modified, b.txt's change staged and untracked .build/out.o; cargo-home; status."""
    tpl = tmp_path / "template"
    clone = tpl / "clone"
    clone.mkdir(parents=True)
    git(clone, "init", "-q")
    (clone / "a.txt").write_text("head\n")
    (clone / "b.txt").write_text("b head\n")
    git(clone, "add", "a.txt", "b.txt")
    git(clone, "commit", "-q", "-m", "fixture")
    head = git(clone, "rev-parse", "HEAD").strip()
    (clone / "a.txt").write_text("modified\n")
    (clone / "b.txt").write_text("b staged\n")
    git(clone, "add", "b.txt")
    out = clone / ".build" / "out.o"
    out.parent.mkdir()
    out.write_bytes(b"object")
    os.utime(out, (OUT_MTIME, OUT_MTIME))
    reg = tpl / "cargo-home" / "registry"
    reg.mkdir(parents=True)
    (reg / "x.txt").write_text("crate\n")
    (tpl / "status.json").write_text(json.dumps(
        {"status": "normal", "returncode": 0, "case": "fx-01", "head": head, "zone": "apps/x"}))
    return tpl, head


def test_restore_puts_template_at_same_paths_and_resets_tracked_files(template, tmp_path):
    # Proves --warm's gate: the clone and CARGO_HOME come back at the run's paths with build output and its mtime
    # kept, tracked files (worktree and index) reset to HEAD, and the template itself left as it was.
    tpl, head = template
    root = tmp_path / "root"
    clone = root / "w" / "clone"
    cargo_home = root / "cargo-home"
    status = W.restore(tpl, clone, cargo_home, "fx-01", head)
    assert status["case"] == "fx-01" and status["head"] == head
    assert (clone / "a.txt").read_text() == "head\n"
    assert (clone / "b.txt").read_text() == "b head\n"
    assert git(clone, "status", "--porcelain", "--untracked-files=no") == ""
    out = clone / ".build" / "out.o"
    assert out.read_bytes() == b"object"
    assert int(out.stat().st_mtime) == OUT_MTIME
    assert (cargo_home / "registry" / "x.txt").read_text() == "crate\n"
    # The template is untouched: its a.txt is still modified and b.txt's change still staged.
    assert (tpl / "clone" / "a.txt").read_text() == "modified\n"
    assert git(tpl / "clone", "diff", "--cached", "--name-only").split() == ["b.txt"]
    assert int((tpl / "clone" / ".build" / "out.o").stat().st_mtime) == OUT_MTIME


def test_restore_refuses_template_without_status_or_for_another_head(template, tmp_path):
    # Proves restore refuses a template it cannot vouch for: no status.json, or one saved at a different commit.
    tpl, head = template
    with pytest.raises(S.SetupError):
        W.restore(tpl, tmp_path / "r1" / "w" / "clone", tmp_path / "r1" / "cargo-home", "fx-01", "0" * 40)
    (tpl / "status.json").unlink()
    with pytest.raises(S.SetupError):
        W.restore(tpl, tmp_path / "r2" / "w" / "clone", tmp_path / "r2" / "cargo-home", "fx-01", head)


def test_prerun_save_runs_only_argv_and_saves_template(tmp_path, monkeypatch):
    # Proves --prerun-save's gate: the one command run is the given argv (no claude, no model), its output lands in
    # the template's clone with .claude removed, clone and CARGO_HOME are moved in, and status.json records the
    # result and the swift/rust exit codes from the log's "prerun exit" line. A second save to the same dst refuses.
    clone = tmp_path / "run" / "w" / "clone"
    (clone / ".claude" / "agents").mkdir(parents=True)
    (clone / ".claude" / "agents" / "x.md").write_text("agent\n")
    (clone / "src.txt").write_text("src\n")
    cargo_home = tmp_path / "run" / "cargo-home"
    cargo_home.mkdir()
    (cargo_home / "c.txt").write_text("c\n")
    argv = ["/bin/sh", "-c", "echo built > built.txt; echo 'prerun exit swift=0 rust=3'"]
    meta = {"case": "fx-01", "head": "abc1234", "zone": "apps/x"}

    seen = []
    real = T.run_capped

    def recording(a, *args, **kwargs):
        seen.append(list(a))
        return real(a, *args, **kwargs)

    # Patched in both places so the record holds however rr.warm reaches run_capped.
    monkeypatch.setattr(T, "run_capped", recording)
    monkeypatch.setattr(W, "run_capped", recording, raising=False)

    dst = tmp_path / "warm" / "fx-01"
    status = W.prerun_save(dst, argv, clone, cargo_home, dict(os.environ), 30, meta)

    assert seen == [argv]
    assert (dst / "clone" / "built.txt").read_text() == "built\n"
    assert (dst / "clone" / "src.txt").exists()
    assert not (dst / "clone" / ".claude").exists()
    assert (dst / "cargo-home" / "c.txt").read_text() == "c\n"
    assert not clone.exists() and not cargo_home.exists()
    assert "prerun exit swift=0 rust=3" in (dst / "prerun.log").read_text()
    saved = json.loads((dst / "status.json").read_text())
    assert saved == status
    assert saved["status"] == "normal" and saved["returncode"] == 0
    assert saved["swift_rc"] == 0 and saved["rust_rc"] == 3
    assert {k: saved[k] for k in ("case", "head", "zone")} == meta
    assert isinstance(saved["elapsed_s"], (int, float))

    clone.mkdir(parents=True)
    cargo_home.mkdir()
    with pytest.raises(FileExistsError):
        W.prerun_save(dst, argv, clone, cargo_home, dict(os.environ), 30, meta)


def test_zone_test_command_matches_snapshot():
    # Proves the pre-run command byte for byte: swift zone tests, then rust when `<zone>/rust` exists, then the
    # "prerun exit" line prerun_save parses.
    assert W.zone_test_command("apps/x") == (
        "make --no-print-directory test-one DIR=apps/x; a=$?; "
        "if [ -d apps/x/rust ]; then make --no-print-directory test-one "
        "DIR=apps/x/rust; b=$?; else b=0; fi; echo \"prerun exit swift=$a rust=$b\"")


@pytest.fixture
def stable_base():
    # A fresh base under /private/tmp, where real runs put their roots; never one of the rr-* roots of a live round.
    base = Path(f"/private/tmp/rrtest-{secrets.token_hex(4)}")
    yield base
    shutil.rmtree(base, ignore_errors=True)


def test_stable_root_is_fixed_per_case_held_once_and_refused_under_devlop(stable_base):
    # Proves the warm run root is the same path every time (so restored build output stays valid), that a held root
    # refuses a second run, and that a base under ~/devlop is refused before anything is created.
    root = W.stable_root(stable_base, "fx-01")
    assert root == stable_base / "rr-fx-01"
    assert root.is_dir()
    with pytest.raises(FileExistsError):
        W.stable_root(stable_base, "fx-01")
    bad = Path.home() / "devlop" / "x"
    existed = bad.exists()
    with pytest.raises(S.SetupError):
        W.stable_root(bad, "fx-01")
    assert not (bad / "rr-fx-01").exists()
    assert bad.exists() == existed
