"""rr.warm: warm builds.

A warm template is a clone and a CARGO_HOME saved after one pre-run of the zone's tests (prerun_save); a later run
restores the template at the same paths it was built at (restore) so the build output stays valid, resets the
tracked files to HEAD, and refuses a template made for another case or commit. stable_root gives the fixed
per-case run root those same paths need. Integration fixtures use a `git init` repo in tmp_path and a stub argv in
place of the make command; nothing here builds, clones a real repo or runs a model.
"""
import json
import os
import secrets
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

from conftest import _integration_only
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


def mkroot(root: Path) -> W.RootId:
    """Make the run root folder and return its identity, as stable_root does for a real run (stable_root itself
    refuses a base under ~/devlop, where tmp_path lives)."""
    root.mkdir()
    st = os.lstat(root)
    return W.RootId(st.st_dev, st.st_ino)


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


@pytest.fixture
def guard_template(tmp_path, monkeypatch):
    """A status-only stand-in for guards that must refuse before copying or running git."""
    tpl = tmp_path / "template"
    tpl.mkdir()
    head = "a" * 40
    (tpl / "status.json").write_text(json.dumps(
        {"status": "normal", "returncode": 0, "case": "fx-01", "head": head, "zone": "apps/x"}))
    monkeypatch.setattr(W, "_copy", lambda *_: pytest.fail("restore must refuse before copying"))
    return tpl, head


@_integration_only
def test_restore_puts_template_at_same_paths_and_resets_tracked_files(template, tmp_path):
    # Proves --warm's gate: the clone and CARGO_HOME come back at the run's paths with build output and its mtime
    # kept, tracked files (worktree and index) reset to HEAD, and the template itself left as it was.
    tpl, head = template
    root = tmp_path / "root"
    rid = mkroot(root)
    clone = root / "w" / "clone"
    cargo_home = root / "cargo-home"
    status = W.restore(tpl, clone, cargo_home, "fx-01", head, run_root=root, run_root_id=rid, survivor_writable=())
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


def test_restore_refuses_template_without_status_or_for_another_head(guard_template, tmp_path):
    # Proves restore refuses a template it cannot vouch for: no status.json, or one saved at a different commit.
    tpl, head = guard_template
    rid1 = mkroot(tmp_path / "r1")
    with pytest.raises(S.SetupError):
        W.restore(tpl, tmp_path / "r1" / "w" / "clone", tmp_path / "r1" / "cargo-home", "fx-01", "0" * 40,
                  run_root=tmp_path / "r1", run_root_id=rid1, survivor_writable=())
    (tpl / "status.json").unlink()
    rid2 = mkroot(tmp_path / "r2")
    with pytest.raises(S.SetupError):
        W.restore(tpl, tmp_path / "r2" / "w" / "clone", tmp_path / "r2" / "cargo-home", "fx-01", head,
                  run_root=tmp_path / "r2", run_root_id=rid2, survivor_writable=())


@_integration_only
def test_restore_survivor_planting_git_symlink_after_check_is_not_used(template, tmp_path, monkeypatch):
    # Proves restore's git commands cannot be redirected by a prerun process that outlived the prerun (setsid, still
    # sandboxed, so it can still write the run root). The wrapper stands in for that survivor: on restore's first git
    # call it plants a symlink to a decoy repository's .git as `.git` of the final run-root clone, making that folder
    # when it is missing or moving a real .git there aside. With staging, the expected outcome is the refusal branch
    # below (the rename into place finds the survivor's non-empty folder). The plant sits after
    # _check_git_dir and before the checkout because that is the window a racing survivor gets: the check has
    # already passed, and a git run at the run-root path would then follow the link. The planted path is always the
    # final run-root clone the test passes in, whatever folder restore runs git in, so a restore that checks and
    # checks out somewhere the survivor cannot reach is not affected by the plant. Passes either way restore
    # defends, and in both the decoy's index and HEAD are untouched: it returns with a real .git folder at the clone
    # and nothing there resolving into the decoy; or it refuses (SetupError), and the clone holds only the survivor's
    # plant, its .git symlink unchanged, so restore neither followed nor replaced it and placed nothing of its own.
    tpl, head = template
    decoy = tmp_path / "decoy"
    decoy.mkdir()
    git(decoy, "init", "-q")
    (decoy / "a.txt").write_text("decoy\n")
    git(decoy, "add", "a.txt")
    git(decoy, "commit", "-q", "-m", "decoy")
    decoy_git = decoy / ".git"
    index_before = (decoy_git / "index").read_bytes()
    head_before = (decoy_git / "HEAD").read_bytes()

    root = tmp_path / "root"
    rid = mkroot(root)
    clone = root / "w" / "clone"
    cargo_home = root / "cargo-home"
    final_clone = Path(os.path.abspath(clone))
    real_git = W._git
    planted = []

    def survivor(c, *args):
        if not planted:
            planted.append(True)
            dotgit = final_clone / ".git"
            if os.path.lexists(dotgit) and not os.path.islink(dotgit) and dotgit.is_dir():
                os.rename(dotgit, final_clone / ".git.moved")
            else:
                final_clone.mkdir(parents=True, exist_ok=True)
            os.symlink(decoy_git, dotgit)
        return real_git(c, *args)

    monkeypatch.setattr(W, "_git", survivor)

    refused = False
    try:
        W.restore(tpl, clone, cargo_home, "fx-01", head, run_root=root, run_root_id=rid, survivor_writable=())
    except S.SetupError:
        refused = True
    assert planted, "restore ran no git command, so the stand-in survivor never acted"
    assert (decoy_git / "index").read_bytes() == index_before, \
        "restore's git wrote the decoy repository's index through the planted <clone>/.git symlink"
    assert (decoy_git / "HEAD").read_bytes() == head_before, \
        "restore's git rewrote the decoy repository's HEAD through the planted <clone>/.git symlink"
    if not refused:
        decoy_real = os.path.realpath(decoy)
        for p in (final_clone, final_clone / ".git"):
            resolved = os.path.realpath(p)
            assert not (resolved == decoy_real or resolved.startswith(decoy_real + os.sep)), \
                f"{p} resolves into the decoy repository ({resolved}) after restore"
        assert stat.S_ISDIR(os.lstat(final_clone / ".git").st_mode), \
            "restore returned but <clone>/.git is not a real folder"
    else:
        # Refused: the survivor's plant is still there (restore never removes anything at the run-root paths), and
        # restore put nothing of its own beside it, neither following nor replacing the planted symlink.
        assert sorted(os.listdir(final_clone)) == [".git"], \
            f"restore placed something of its own at the refused clone: {sorted(os.listdir(final_clone))}"
        assert os.path.islink(final_clone / ".git") and os.readlink(final_clone / ".git") == str(decoy_git), \
            "restore replaced or changed the survivor's planted <clone>/.git symlink"


def _staging_left(base: Path) -> list[str]:
    """Names in the run base that look like restore's staging folder."""
    return sorted(p.name for p in base.iterdir() if p.name.startswith(W.STAGING_PREFIX))


def test_restore_refuses_staging_parent_a_survivor_can_write_and_clone_outside_run_root(guard_template, tmp_path):
    # Proves restore's two placement guards refuse before anything is copied: a run base (the staging parent) that
    # equals, or lies inside, a folder named in survivor_writable; and a clone that is not inside run_root. In each
    # case nothing is made at the destinations and no staging folder is left in the run base.
    tpl, head = guard_template
    root = tmp_path / "root"
    rid = mkroot(root)
    clone = root / "w" / "clone"
    cargo_home = root / "cargo-home"
    for writable in ((str(tmp_path),), (str(tmp_path.parent),)):
        with pytest.raises(S.SetupError, match="staging parent"):
            W.restore(tpl, clone, cargo_home, "fx-01", head, run_root=root, run_root_id=rid,
                      survivor_writable=writable)
        assert not os.path.lexists(root / "w") and not os.path.lexists(cargo_home)
        assert _staging_left(tmp_path) == []
    outside = tmp_path / "elsewhere" / "clone"
    with pytest.raises(S.SetupError, match="not inside the run root"):
        W.restore(tpl, outside, cargo_home, "fx-01", head, run_root=root, run_root_id=rid, survivor_writable=())
    assert not os.path.lexists(tmp_path / "elsewhere") and not os.path.lexists(cargo_home)
    assert _staging_left(tmp_path) == []


@_integration_only
def test_restore_leaves_no_staging_folder_on_success_or_refusal(template, tmp_path):
    # Proves restore removes its staging folder: after a restore that succeeds, nothing named .rr-restore-* is left
    # in the run base; after one refused in staging (the template's .git holds a symlink, which _check_git_dir
    # refuses), the staging folder is gone too and nothing was moved to the clone or CARGO_HOME paths.
    tpl, head = template
    root = tmp_path / "root"
    rid = mkroot(root)
    W.restore(tpl, root / "w" / "clone", root / "cargo-home", "fx-01", head, run_root=root, run_root_id=rid,
              survivor_writable=())
    assert (root / "w" / "clone" / ".git").is_dir()
    assert _staging_left(tmp_path) == []

    root2 = tmp_path / "root2"
    rid2 = mkroot(root2)
    os.symlink(tmp_path / "decoy-config", tpl / "clone" / ".git" / "linked")
    with pytest.raises(S.SetupError, match="symlink"):
        W.restore(tpl, root2 / "w" / "clone", root2 / "cargo-home", "fx-01", head, run_root=root2,
                  run_root_id=rid2, survivor_writable=())
    assert _staging_left(tmp_path) == []
    assert not os.path.lexists(root2 / "w" / "clone") and not os.path.lexists(root2 / "cargo-home")


@_integration_only
def test_restore_refuses_symlink_at_intermediate_clone_component(template, tmp_path):
    # Proves the move into the run root does not follow a symlink on the way: `<root>/w`, a symlink to a folder
    # outside the run root made before restore, is refused (SetupError), the folder it names stays empty, and the
    # staging folder is removed.
    tpl, head = template
    root = tmp_path / "root"
    rid = mkroot(root)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    os.symlink(elsewhere, root / "w")
    with pytest.raises(S.SetupError, match="into place"):
        W.restore(tpl, root / "w" / "clone", root / "cargo-home", "fx-01", head, run_root=root, run_root_id=rid,
                  survivor_writable=())
    assert list(elsewhere.iterdir()) == []
    assert _staging_left(tmp_path) == []


def test_restore_refuses_run_root_swapped_for_symlink(guard_template, tmp_path):
    # Proves restore does not follow a run root a survivor swapped for a symlink after it was made: the survivor's
    # grant covers the run root's own name, so it can move the root aside and put a symlink to any folder in its
    # place. Tried with the clone as run.py gives it, resolved by S.contained (so it already lies in the symlink's
    # target), and spelled under the run root as given. Restore refuses both, the target stays empty, and no staging
    # folder is left in the run base.
    tpl, head = guard_template
    root = tmp_path / "root"
    rid = mkroot(root)
    os.rename(root, tmp_path / "root.aside")
    outside = tmp_path / "outside"
    outside.mkdir()
    os.symlink(outside, root)
    for clone in (S.contained(root / "w" / "clone", root), root / "w" / "clone"):
        with pytest.raises(S.SetupError):
            W.restore(tpl, clone, root / "cargo-home", "fx-01", head, run_root=root, run_root_id=rid,
                      survivor_writable=())
        assert list(outside.iterdir()) == []
        assert _staging_left(tmp_path) == []


@_integration_only
def test_restore_refuses_template_clone_that_is_a_symlink(template, tmp_path):
    # Proves restore does not check or check out through a template clone that is a symlink (a prerun could swap its
    # clone folder for one before prerun_save's rename): cp copies the link itself into staging, and restore refuses
    # the staged copy before any git command. The checkout the link names keeps its index bytes, nothing is placed at
    # the clone or CARGO_HOME path, and no staging folder is left.
    tpl, head = template
    payload = tmp_path / "payload"
    os.rename(tpl / "clone", payload)
    os.symlink(payload, tpl / "clone")
    index_before = (payload / ".git" / "index").read_bytes()
    root = tmp_path / "root"
    rid = mkroot(root)
    with pytest.raises(S.SetupError):
        W.restore(tpl, root / "w" / "clone", root / "cargo-home", "fx-01", head, run_root=root, run_root_id=rid,
                  survivor_writable=())
    assert (payload / ".git" / "index").read_bytes() == index_before
    assert not os.path.lexists(root / "w" / "clone") and not os.path.lexists(root / "cargo-home")
    assert _staging_left(tmp_path) == []


@_integration_only
def test_restore_refuses_template_cargo_home_that_is_a_symlink(template, tmp_path):
    # Proves the same for the template's cargo-home: a symlink there is refused in staging, so restore never renames
    # a link into the run root as CARGO_HOME. The folder it names is untouched, nothing is placed at the clone or
    # CARGO_HOME path, and no staging folder is left.
    tpl, head = template
    target = tmp_path / "cargo-target-home"
    os.rename(tpl / "cargo-home", target)
    os.symlink(target, tpl / "cargo-home")

    def snapshot() -> dict:
        # Every entry by relative path: a file's bytes, None for a folder, so an overwrite or an addition shows.
        return {str(p.relative_to(target)): (None if p.is_dir() else p.read_bytes()) for p in target.rglob("*")}

    before = snapshot()
    root = tmp_path / "root"
    rid = mkroot(root)
    with pytest.raises(S.SetupError):
        W.restore(tpl, root / "w" / "clone", root / "cargo-home", "fx-01", head, run_root=root, run_root_id=rid,
                  survivor_writable=())
    assert snapshot() == before
    assert not os.path.lexists(root / "w" / "clone") and not os.path.lexists(root / "cargo-home")
    assert _staging_left(tmp_path) == []


def test_restore_refuses_run_root_replaced_by_new_folder(guard_template, tmp_path):
    # Proves restore checks the run root is the folder stable_root made: moved aside and replaced by a fresh real
    # folder of the same name (what a survivor's grant on the name allows), it is refused as an identity mismatch
    # before anything is copied; nothing is placed in either folder and no staging folder is left.
    tpl, head = guard_template
    root = tmp_path / "root"
    rid = mkroot(root)
    aside = tmp_path / "root.aside"
    os.rename(root, aside)
    root.mkdir()
    with pytest.raises(S.SetupError, match="not the folder stable_root made"):
        W.restore(tpl, root / "w" / "clone", root / "cargo-home", "fx-01", head, run_root=root, run_root_id=rid,
                  survivor_writable=())
    assert list(root.iterdir()) == [] and list(aside.iterdir()) == []
    assert _staging_left(tmp_path) == []


@_integration_only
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
    # refuses a second run, and that a base under ~/devlop is refused before anything is created. The RootId it
    # returns is the made folder's own (st_dev, st_ino), the identity restore checks.
    root, rid = W.stable_root(stable_base, "fx-01")
    assert root == stable_base / "rr-fx-01"
    assert root.is_dir()
    st = os.lstat(root)
    assert rid == W.RootId(st.st_dev, st.st_ino)
    with pytest.raises(FileExistsError):
        W.stable_root(stable_base, "fx-01")
    bad = Path.home() / "devlop" / "x"
    existed = bad.exists()
    with pytest.raises(S.SetupError):
        W.stable_root(bad, "fx-01")
    assert not (bad / "rr-fx-01").exists()
    assert bad.exists() == existed
