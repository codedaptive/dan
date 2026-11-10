"""rr.gitsafe: every git command the harness runs on a clone or a template goes through one helper, which turns hooks,
fsmonitor, the user's attributes file and submodule recursion off (SAFE_FLAGS) and empties every configured filter
driver (smudge, clean and process set to "", required to false), so a checkout or status on a repository the harness
did not write (a source repo's committed .gitattributes, a template's .git written by a sandboxed prerun, the user's
global config) runs nothing but git. warm.restore also ignores submodules in its status, refuses a template clone
whose .git is not a real folder, and names the git folder and work tree explicitly so core.worktree cannot move its
checkout.

Fixtures are tiny repos under pytest's tmp_path. Git runs isolated from the user's and the system's config
(GIT_CONFIG_GLOBAL, GIT_CONFIG_NOSYSTEM), except where a test points GIT_CONFIG_GLOBAL at a fixture config of its
own. "Evil" hooks, filters and fsmonitor commands only touch a marker file; a marker that exists after the harness
call means git ran it. rr.gitsafe is imported inside the tests that need it, so the behaviour tests run (and fail on
their markers) before the module exists.
"""
import ast
import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import _integration_only
from rr import clone as C
from rr import setup as S
from rr import swiftpmcache as SPC
from rr import warm as W

HARNESS = Path(__file__).resolve().parent.parent
# Resolved once, before any test puts a recording stub named `git` first on PATH.
REAL_GIT = shutil.which("git")
# The flags the contract fixes, written out here rather than read from gitsafe.SAFE_FLAGS, so the recorded-argv
# test checks the harness against an independent copy.
SAFE_FLAGS = ("-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-c", "core.attributesFile=/dev/null",
              "-c", "submodule.recurse=false")


def _iso_env(home: Path, global_cfg="/dev/null") -> dict:
    """os.environ with git's global config at global_cfg (default: none) and no system config."""
    return {**os.environ, "GIT_CONFIG_GLOBAL": str(global_cfg), "GIT_CONFIG_NOSYSTEM": "1", "HOME": str(home),
            "GIT_TERMINAL_PROMPT": "0"}


def git(repo: Path, *args: str, env: dict) -> str:
    return subprocess.run([REAL_GIT, "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(repo), *args],
                          env=env, check=True, capture_output=True, text=True).stdout


def _isolate(monkeypatch, home: Path, global_cfg="/dev/null") -> None:
    """The harness call's environment: git's global config at global_cfg, no system config."""
    for k, v in _iso_env(home, global_cfg).items():
        if k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "HOME", "GIT_TERMINAL_PROMPT"):
            monkeypatch.setenv(k, v)


def _script(path: Path, body: str) -> Path:
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(0o755)
    return path


class Evil:
    """A filter script (touches the marker named in $1, then prefixes every line with EVIL:, so a smudged file
    differs from its blob), a hooks folder whose post-checkout touches a marker, and an fsmonitor script that
    touches a marker. markers() lists those that exist."""

    def __init__(self, d: Path):
        d.mkdir()
        self.d = d
        self.filter = _script(d / "filter.sh", 'touch "$1"\nsed "s/^/EVIL:/"\n')
        self.hooks = d / "hooks"
        self.hooks.mkdir()
        _script(self.hooks / "post-checkout", f"touch {shlex.quote(str(d / 'm-hook'))}\n")
        self.fsmonitor = _script(d / "fsmonitor.sh", f"touch {shlex.quote(str(d / 'm-fsmonitor'))}\n")

    def set_filter(self, cfg: Path, env: dict, name: str = "evil") -> None:
        """Define filter.<name> (smudge, clean, required) in the config file cfg."""
        for key, val in ((f"filter.{name}.smudge", f"{self.filter} {self.d / 'm-smudge'}"),
                         (f"filter.{name}.clean", f"{self.filter} {self.d / 'm-clean'}"),
                         (f"filter.{name}.required", "true")):
            subprocess.run([REAL_GIT, "config", "--file", str(cfg), key, val], env=env, check=True)

    def markers(self) -> list[str]:
        return sorted(p.name for p in self.d.glob("m-*"))


def _source(tmp_path: Path, env: dict) -> tuple[Path, str, str]:
    """source repo: c1 with a.txt (filtered by the committed .gitattributes) and b.txt (filtered only through a
    global attributes file), then c2, a later commit. Returns (repo, c1, c2)."""
    src = tmp_path / "source"
    src.mkdir()
    git(src, "init", "-q", "-b", "main", env=env)
    (src / ".gitattributes").write_text("a.txt filter=evil\n")
    (src / "a.txt").write_text("alpha\n")
    (src / "b.txt").write_text("beta\n")
    git(src, "add", ".gitattributes", "a.txt", "b.txt", env=env)
    git(src, "commit", "-q", "-m", "c1", env=env)
    c1 = git(src, "rev-parse", "HEAD", env=env).strip()
    (src / "c.txt").write_text("later\n")
    git(src, "add", "c.txt", env=env)
    git(src, "commit", "-q", "-m", "c2", env=env)
    c2 = git(src, "rev-parse", "HEAD", env=env).strip()
    return src, c1, c2


def _template(tmp_path: Path, env: dict, evil: Evil | None = None, driver: str = "evil") -> tuple[Path, str]:
    """A warm template (rr/warm.py restore's input): template/clone with a.txt modified after the commit, template/
    cargo-home, and status.json naming case fx-01 at the clone's head. With `evil`, the clone's .git is what a
    prerun could leave: .git/config defines filter.<driver> (smudge, clean, required) and core.fsmonitor,
    .git/info/attributes routes every file through filter.<driver>, and .git/hooks/post-checkout touches a marker."""
    tpl = tmp_path / "template"
    clone = tpl / "clone"
    clone.mkdir(parents=True)
    git(clone, "init", "-q", env=env)
    (clone / "a.txt").write_text("head\n")
    (clone / "b.txt").write_text("b head\n")
    git(clone, "add", "a.txt", "b.txt", env=env)
    git(clone, "commit", "-q", "-m", "fixture", env=env)
    head = git(clone, "rev-parse", "HEAD", env=env).strip()
    (clone / "a.txt").write_text("modified\n")
    (tpl / "cargo-home" / "registry").mkdir(parents=True)
    (tpl / "status.json").write_text(json.dumps({"status": "normal", "returncode": 0, "case": "fx-01", "head": head,
                                                 "zone": "apps/x"}))
    if evil is not None:
        cfg = clone / ".git" / "config"
        evil.set_filter(cfg, env, driver)
        subprocess.run([REAL_GIT, "config", "--file", str(cfg), "core.fsmonitor", str(evil.fsmonitor)], env=env,
                       check=True)
        (clone / ".git" / "info").mkdir(exist_ok=True)
        (clone / ".git" / "info" / "attributes").write_text(f"* filter={driver}\n")
        (clone / ".git" / "hooks").mkdir(exist_ok=True)
        shutil.copy2(evil.hooks / "post-checkout", clone / ".git" / "hooks" / "post-checkout")
    return tpl, head


# ---- behaviour: the harness's checkouts run no hook, filter or fsmonitor ---------------------------------------

@_integration_only
def test_make_clone_runs_no_global_hook_filter_or_fsmonitor(tmp_path, monkeypatch):
    # Proves item 2 for make_clone: with a global config naming a hooks folder (post-checkout), a filter driver the
    # source's committed .gitattributes routes a.txt through, an attributes file routing b.txt through it, and an
    # fsmonitor command, the clone's checkout runs none of them and the files hold the committed bytes.
    home = tmp_path / "home"
    home.mkdir()
    src, c1, _c2 = _source(tmp_path, _iso_env(home))
    evil = Evil(tmp_path / "evil")
    gcfg = tmp_path / "global.gitconfig"
    env = _iso_env(home)
    evil.set_filter(gcfg, env)
    attrs = tmp_path / "global.attributes"
    attrs.write_text("b.txt filter=evil\n")
    for key, val in (("core.hooksPath", str(evil.hooks)), ("core.fsmonitor", str(evil.fsmonitor)),
                     ("core.attributesFile", str(attrs))):
        subprocess.run([REAL_GIT, "config", "--file", str(gcfg), key, val], env=env, check=True)
    _isolate(monkeypatch, home, gcfg)
    dest = tmp_path / "clone"
    C.make_clone(src, c1, dest)
    assert evil.markers() == []
    assert (dest / "a.txt").read_bytes() == b"alpha\n"
    assert (dest / "b.txt").read_bytes() == b"beta\n"


@_integration_only
def test_restore_runs_no_template_filter_hook_or_fsmonitor(tmp_path, monkeypatch):
    # Proves item 2 for warm.restore: a template whose .git/config defines a filter (smudge, clean, required),
    # .git/info/attributes routes every file through it, .git/hooks has a post-checkout and core.fsmonitor names a
    # command; the restore's reset and status run none of them and a.txt is back to its committed bytes.
    home = tmp_path / "home"
    home.mkdir()
    evil = Evil(tmp_path / "evil")
    tpl, head = _template(tmp_path, _iso_env(home), evil)
    _isolate(monkeypatch, home)
    root = tmp_path / "root"
    root.mkdir()
    W.restore(tpl, root / "clone", root / "cargo-home", "fx-01", head, run_root=root, run_root_id=_root_id(root),
              survivor_writable=())
    assert evil.markers() == []
    assert (root / "clone" / "a.txt").read_bytes() == b"head\n"
    assert (root / "clone" / "b.txt").read_bytes() == b"b head\n"


@_integration_only
def test_argv_refuses_filter_name_with_equals(tmp_path, monkeypatch):
    # Proves gitsafe.argv refuses a repo whose config defines a filter driver named with "=" (here "x=y"): git splits
    # `-c filter.x=y.smudge=` at its first "=", so no override can turn that driver off. Refused before any git
    # command but the config read runs, so the driver's smudge writes no marker.
    from rr import gitsafe as G
    home = tmp_path / "home"
    home.mkdir()
    env = _iso_env(home)
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", env=env)
    evil = Evil(tmp_path / "evil")
    evil.set_filter(repo / ".git" / "config", env, "x=y")
    _isolate(monkeypatch, home)
    assert "x=y" in G.filter_names(repo)
    with pytest.raises(ValueError):
        G.argv(repo, "status")
    assert evil.markers() == []


@_integration_only
def test_restore_refuses_template_with_filter_name_with_equals(tmp_path, monkeypatch):
    # Proves warm.restore refuses a template whose .git/config defines a filter driver "x=y" that .git/info/attributes
    # routes every file through: gitsafe's ValueError surfaces from the reset (restore does not catch it), and the
    # driver's smudge and clean, the hook and the fsmonitor write no marker.
    home = tmp_path / "home"
    home.mkdir()
    evil = Evil(tmp_path / "evil")
    tpl, head = _template(tmp_path, _iso_env(home), evil, driver="x=y")
    _isolate(monkeypatch, home)
    root = tmp_path / "root"
    root.mkdir()
    with pytest.raises(ValueError):
        W.restore(tpl, root / "clone", root / "cargo-home", "fx-01", head, run_root=root,
                  run_root_id=_root_id(root), survivor_writable=())
    assert evil.markers() == []


# ---- warm.restore on a template whose .git could steer git elsewhere ------------------------------------------

def _root_id(root) -> W.RootId:
    """The run root folder's identity, as stable_root returns it for a real run (stable_root refuses a base under
    ~/devlop, where tmp_path lives)."""
    st = os.lstat(root)
    return W.RootId(st.st_dev, st.st_ino)


def _restore_collect(tpl: Path, root: Path, head: str):
    """warm.restore into root/clone and root/cargo-home, with root (made here when absent) as the run root; returns
    the SetupError it raised, or None. Collected rather than raised so a test checks its markers or the outside
    folder first, whatever restore did."""
    root.mkdir(exist_ok=True)
    try:
        W.restore(tpl, root / "clone", root / "cargo-home", "fx-01", head, run_root=root, run_root_id=_root_id(root),
                  survivor_writable=())
    except S.SetupError as e:
        return e
    return None


def _submodule_template(tmp_path: Path, env: dict, evil: Evil) -> tuple[Path, str]:
    """A warm template whose clone has a populated submodule sub/ (fetched from a fixture repo over file://) that
    commits `.gitattributes` `* filter=evil` and s.txt. The submodule's own config (.git/modules/sub/config, which
    the parent's config does not include, so the parent's filter_names does not see it) defines filter.evil, smudge
    and clean writing markers. status.json names the commit that added the submodule."""
    subsrc = tmp_path / "subsrc"
    subsrc.mkdir()
    git(subsrc, "init", "-q", "-b", "main", env=env)
    (subsrc / ".gitattributes").write_text("* filter=evil\n")
    (subsrc / "s.txt").write_text("sub\n")
    git(subsrc, "add", ".gitattributes", "s.txt", env=env)
    git(subsrc, "commit", "-q", "-m", "sub", env=env)
    tpl, _head = _template(tmp_path, env)
    clone = tpl / "clone"
    git(clone, "-c", "protocol.file.allow=always", "submodule", "add", "-q", f"file://{subsrc}", "sub", env=env)
    git(clone, "commit", "-q", "-m", "add sub", env=env)
    head = git(clone, "rev-parse", "HEAD", env=env).strip()
    status = json.loads((tpl / "status.json").read_text())
    (tpl / "status.json").write_text(json.dumps({**status, "head": head}))
    sub_cfg = clone / ".git" / "modules" / "sub" / "config"
    assert sub_cfg.is_file(), sub_cfg
    evil.set_filter(sub_cfg, env)
    return tpl, head


@_integration_only
def test_restore_runs_no_submodule_filter_in_status(tmp_path, monkeypatch):
    # Proves (security blocker) warm.restore's status does not recurse into a submodule whose own config defines a
    # filter: with sub/s.txt's mtime moved, a recursing status would run the submodule's clean filter to compare it.
    # No marker is written, and restore succeeds.
    home = tmp_path / "home"
    home.mkdir()
    evil = Evil(tmp_path / "evil")
    tpl, head = _submodule_template(tmp_path, _iso_env(home), evil)
    os.utime(tpl / "clone" / "sub" / "s.txt", (1_600_000_000, 1_600_000_000))
    _isolate(monkeypatch, home)
    err = _restore_collect(tpl, tmp_path / "root", head)
    assert evil.markers() == [], (evil.markers(), err)
    assert err is None, err


@_integration_only
def test_restore_checkout_ignores_submodule_recurse_in_template_config(tmp_path, monkeypatch):
    # Proves warm.restore's checkout does not recurse into a submodule even when the template's .git/config sets
    # submodule.recurse=true: the submodule's s.txt, changed in the template, would be checked out through the
    # submodule's smudge filter. No smudge marker is written.
    home = tmp_path / "home"
    home.mkdir()
    env = _iso_env(home)
    evil = Evil(tmp_path / "evil")
    tpl, head = _submodule_template(tmp_path, env, evil)
    subprocess.run([REAL_GIT, "config", "--file", str(tpl / "clone" / ".git" / "config"), "submodule.recurse",
                    "true"], env=env, check=True)
    (tpl / "clone" / "sub" / "s.txt").write_text("changed in the template\n")
    _isolate(monkeypatch, home)
    err = _restore_collect(tpl, tmp_path / "root", head)
    assert "m-smudge" not in evil.markers(), (evil.markers(), err)


@_integration_only
def test_restore_core_worktree_writes_nothing_outside(tmp_path, monkeypatch):
    # Proves (security finding) a template .git/config core.worktree naming a folder outside the clone cannot move
    # restore's checkout there: the outside folder stays empty, whether restore resets in place or refuses.
    home = tmp_path / "home"
    home.mkdir()
    env = _iso_env(home)
    tpl, head = _template(tmp_path, env)
    outside = tmp_path / "outside"
    outside.mkdir()
    subprocess.run([REAL_GIT, "config", "--file", str(tpl / "clone" / ".git" / "config"), "core.worktree",
                    str(outside)], env=env, check=True)
    _isolate(monkeypatch, home)
    err = _restore_collect(tpl, tmp_path / "root", head)
    assert sorted(p.name for p in outside.iterdir()) == [], err


def _victim(tmp_path: Path, env: dict) -> Path:
    """A separate repo with a.txt and b.txt committed and a change to b.txt staged (the index differs from HEAD)."""
    v = tmp_path / "victim"
    v.mkdir()
    git(v, "init", "-q", env=env)
    (v / "a.txt").write_text("victim a\n")
    (v / "b.txt").write_text("victim b\n")
    git(v, "add", "a.txt", "b.txt", env=env)
    git(v, "commit", "-q", "-m", "victim", env=env)
    (v / "b.txt").write_text("victim b staged\n")
    git(v, "add", "b.txt", env=env)
    return v


@_integration_only
@pytest.mark.parametrize("kind", ["gitfile", "symlink"])
def test_restore_refuses_clone_git_pointing_elsewhere(tmp_path, monkeypatch, kind):
    # Proves warm.restore refuses a template clone whose .git is not a real folder (a `gitdir:` file or a symlink,
    # here to another repo's .git) with SetupError, before any git command: the other repo's index, with its staged
    # change, is left byte for byte as it was.
    home = tmp_path / "home"
    home.mkdir()
    env = _iso_env(home)
    tpl, head = _template(tmp_path, env)
    victim = _victim(tmp_path, env)
    dotgit = tpl / "clone" / ".git"
    shutil.rmtree(dotgit)
    if kind == "gitfile":
        dotgit.write_text(f"gitdir: {victim / '.git'}\n")
    else:
        dotgit.symlink_to(victim / ".git", target_is_directory=True)
    index_before = (victim / ".git" / "index").read_bytes()
    _isolate(monkeypatch, home)
    err = _restore_collect(tpl, tmp_path / "root", head)
    assert (victim / ".git" / "index").read_bytes() == index_before, err
    assert git(victim, "diff", "--cached", "--name-only", env=env).split() == ["b.txt"]
    assert err is not None


@_integration_only
def test_restore_refuses_clone_git_with_commondir(tmp_path, monkeypatch):
    # Proves warm.restore refuses a template clone whose real .git folder holds a `commondir` naming another repo's
    # .git (git takes config, refs and objects from there, --git-dir or not) with SetupError, before any git command:
    # none of the other repo's file content reaches the clone, and its filter (configured in its .git/config and
    # routed by its .git/info/attributes) and post-checkout hook write no marker.
    home = tmp_path / "home"
    home.mkdir()
    env = _iso_env(home)
    tpl, head = _template(tmp_path, env)
    victim = tmp_path / "victim"
    victim.mkdir()
    git(victim, "init", "-q", env=env)
    for name in ("a.txt", "b.txt", "v.txt"):
        (victim / name).write_text(f"VICTIM {name}\n")
    git(victim, "add", "a.txt", "b.txt", "v.txt", env=env)
    git(victim, "commit", "-q", "-m", "victim", env=env)
    evil = Evil(tmp_path / "evil")
    evil.set_filter(victim / ".git" / "config", env)
    (victim / ".git" / "info").mkdir(exist_ok=True)
    (victim / ".git" / "info" / "attributes").write_text("* filter=evil\n")
    (victim / ".git" / "hooks").mkdir(exist_ok=True)
    shutil.copy2(evil.hooks / "post-checkout", victim / ".git" / "hooks" / "post-checkout")
    (tpl / "clone" / ".git" / "commondir").write_text(f"{victim / '.git'}\n")
    _isolate(monkeypatch, home)
    root = tmp_path / "root"
    err = _restore_collect(tpl, root, head)
    leaked = sorted(str(p.relative_to(root / "clone")) for p in (root / "clone").rglob("*")
                    if p.is_file() and b"VICTIM" in p.read_bytes())
    assert leaked == [], (leaked, err)
    assert evil.markers() == [], (evil.markers(), err)
    assert err is not None


def _snapshot(p: Path) -> dict:
    """Every file under p (or p itself when a file), by relative path, with its bytes and mtime."""
    files = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file())
    return {str(f.relative_to(p)) if f != p else ".": (f.read_bytes(), f.stat().st_mtime_ns) for f in files}


@_integration_only
@pytest.mark.parametrize("entry", ["index", "config", "HEAD", "refs"])
def test_restore_refuses_symlink_inside_clone_git(tmp_path, monkeypatch, entry):
    # Proves (security blocker) warm.restore refuses a template clone whose .git is a real folder but holds a symlink
    # (to a file or a folder) pointing outside, with SetupError before any git command: the target is left as it
    # was, byte for byte. "index" points at another repo's index holding a staged change, which a reset through the
    # link would overwrite; the others point at copies of the clone's own config, HEAD and refs outside it.
    home = tmp_path / "home"
    home.mkdir()
    env = _iso_env(home)
    tpl, head = _template(tmp_path, env)
    dotgit = tpl / "clone" / ".git"
    if entry == "index":
        victim = tmp_path / "victim"
        victim.mkdir()
        git(victim, "init", "-q", env=env)
        (victim / "a.txt").write_text("victim a\n")
        git(victim, "add", "a.txt", env=env)
        git(victim, "commit", "-q", "-m", "victim", env=env)
        (victim / "staged.txt").write_text("staged\n")
        git(victim, "add", "staged.txt", env=env)
        target = victim / ".git" / "index"
        (dotgit / "index").unlink()
    else:
        target = tmp_path / "outside" / entry
        target.parent.mkdir()
        shutil.move(str(dotgit / entry), str(target))
    (dotgit / entry).symlink_to(target, target_is_directory=target.is_dir())
    before = _snapshot(target)
    _isolate(monkeypatch, home)
    err = _restore_collect(tpl, tmp_path / "root", head)
    assert _snapshot(target) == before, err
    if entry == "index":
        assert git(victim, "diff", "--cached", "--name-only", env=env).split() == ["staged.txt"]
    assert err is not None


@_integration_only
def test_restore_ignores_replace_refs(tmp_path, monkeypatch):
    # Proves (security finding) warm.restore resets the tracked files to HEAD's own blobs even when the template's
    # .git holds refs/replace/<head> naming a commit with other content: git would otherwise check out and compare
    # against the replacement. After restore, a.txt and b.txt hold the head commit's bytes.
    home = tmp_path / "home"
    home.mkdir()
    env = _iso_env(home)
    tpl, head = _template(tmp_path, env)
    clone = tpl / "clone"
    blob_a = subprocess.run([REAL_GIT, "-C", str(clone), "hash-object", "-w", "--stdin"], input="REPLACED a\n",
                            env=env, check=True, capture_output=True, text=True).stdout.strip()
    blob_b = subprocess.run([REAL_GIT, "-C", str(clone), "hash-object", "-w", "--stdin"], input="REPLACED b\n",
                            env=env, check=True, capture_output=True, text=True).stdout.strip()
    tree = subprocess.run([REAL_GIT, "-C", str(clone), "mktree"],
                          input=f"100644 blob {blob_a}\ta.txt\n100644 blob {blob_b}\tb.txt\n",
                          env=env, check=True, capture_output=True, text=True).stdout.strip()
    other = git(clone, "commit-tree", tree, "-m", "replacement", env=env).strip()
    git(clone, "replace", head, other, env=env)
    assert (clone / ".git" / "refs" / "replace" / head).is_file()
    _isolate(monkeypatch, home)
    root = tmp_path / "root"
    err = _restore_collect(tpl, root, head)
    assert (root / "clone" / "a.txt").read_bytes() == b"head\n", err
    assert (root / "clone" / "b.txt").read_bytes() == b"b head\n", err
    assert err is None, err


@_integration_only
def test_restore_with_relative_destinations(tmp_path, monkeypatch):
    # Proves (R2-A08) warm.restore works with a clone and CARGO_HOME given as paths relative to the current folder:
    # the template lands there and the tracked files are reset to HEAD, as with absolute paths (a relative
    # --git-dir/--work-tree after -C would resolve against the clone and name a folder inside it).
    home = tmp_path / "home"
    home.mkdir()
    env = _iso_env(home)
    tpl, head = _template(tmp_path, env)
    _isolate(monkeypatch, home)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "out").mkdir()
    status = W.restore(tpl, "out/clone", "out/cargo-home", "fx-01", head, run_root="out",
                       run_root_id=_root_id(tmp_path / "out"), survivor_writable=())
    assert status["head"] == head
    clone = tmp_path / "out" / "clone"
    assert (clone / "a.txt").read_bytes() == b"head\n"
    assert git(clone, "status", "--porcelain", "--untracked-files=no", env=env) == ""
    assert (tmp_path / "out" / "cargo-home" / "registry").is_dir()


@_integration_only
@pytest.mark.parametrize("path", ["newsub", " ", "\t"], ids=["newsub", "space", "tab"])
def test_restore_refuses_new_gitlink_in_index(tmp_path, monkeypatch, path):
    # Proves (R2-A09, R2-A10) warm.restore refuses a template whose index holds a gitlink HEAD does not have (staged
    # by the prerun with `update-index --cacheinfo 160000,...`): `checkout HEAD -- .` leaves an index entry absent
    # from HEAD, and a status that ignores submodules does not list it, so the index must be checked against HEAD
    # with gitlinks. Also when the gitlink's path is all whitespace (a single space, a tab), which a check that
    # strips git's output before testing it for emptiness would lose.
    home = tmp_path / "home"
    home.mkdir()
    env = _iso_env(home)
    tpl, head = _template(tmp_path, env)
    git(tpl / "clone", "update-index", "--add", "--cacheinfo", f"160000,{head},{path}", env=env)
    assert git(tpl / "clone", "ls-files", "-z", "-s", env=env).count(f"\t{path}\0") == 1
    _isolate(monkeypatch, home)
    err = _restore_collect(tpl, tmp_path / "root", head)
    assert err is not None, git(tmp_path / "root" / "clone", "ls-files", "-s", env=env)


@_integration_only
def test_filter_names_none_ignores_repo_at_cwd(tmp_path, monkeypatch):
    # Proves (R2-A04) gitsafe.filter_names(None) reads global and system config only: run from inside a repo whose
    # .git/config defines filter.local, it lists the global driver and not "local", and argv(None, ...) carries no
    # override for "local".
    from rr import gitsafe as G
    home = tmp_path / "home"
    home.mkdir()
    gcfg = tmp_path / "global.gitconfig"
    gcfg.write_text("")
    env = _iso_env(home, gcfg)
    subprocess.run([REAL_GIT, "config", "--file", str(gcfg), "filter.glob.smudge", "g"], env=env, check=True)
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", env=env)
    subprocess.run([REAL_GIT, "config", "--file", str(repo / ".git" / "config"), "filter.local.smudge", "l"],
                   env=env, check=True)
    _isolate(monkeypatch, home, gcfg)
    monkeypatch.chdir(repo)
    assert G.filter_names(None) == ["glob"]
    assert not [x for x in G.argv(None, "config", "--file", "x", "--get", "k") if x.startswith("filter.local.")]


# ---- every git invocation carries the safe flags ----------------------------------------------------------------

def _record_stub(bindir: Path, log: Path) -> None:
    """A `git` on PATH that appends its argv to log (arguments separated by \\x1f, invocations ended by \\x1e) and
    execs the real git. RR_GIT_STUB_INNER keeps a git that git itself starts through PATH from being logged."""
    bindir.mkdir()
    _script(bindir / "git",
            'if [ -z "$RR_GIT_STUB_INNER" ]; then\n'
            f'  for a in "$@"; do printf "%s\\037" "$a"; done >> {shlex.quote(str(log))}\n'
            f"  printf '\\036' >> {shlex.quote(str(log))}\n"
            "fi\n"
            f'RR_GIT_STUB_INNER=1 exec {shlex.quote(REAL_GIT)} "$@"\n')


def _logged(log: Path) -> list[list[str]]:
    if not log.exists():
        return []
    return [rec.split("\x1f")[:-1] for rec in log.read_text().split("\x1e")[:-1]]


def _contains_run(argv: list[str], run: tuple) -> bool:
    n = len(run)
    return any(tuple(argv[i:i + n]) == run for i in range(len(argv) - n + 1))


@_integration_only
def test_every_harness_git_call_carries_safe_flags(tmp_path, monkeypatch):
    # Proves every git command make_clone, leak_check, warm.restore and swiftpmcache.origin_urls run goes through
    # PATH's `git` with the safe flags, in order: a stub first on PATH records each invocation, each step makes at
    # least one, and every one recorded holds the SAFE_FLAGS run.
    home = tmp_path / "home"
    home.mkdir()
    src, c1, c2 = _source(tmp_path, _iso_env(home))
    tpl, head = _template(tmp_path, _iso_env(home))
    repos = tmp_path / "repositories"
    (repos / "swift-nio-abc").mkdir(parents=True)
    (repos / "swift-nio-abc" / "config").write_text('[remote "origin"]\n\turl = https://github.com/apple/swift-nio.git\n')
    log = tmp_path / "git-argv.log"
    _record_stub(tmp_path / "bin", log)
    _isolate(monkeypatch, home)
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")
    counts = {}
    (tmp_path / "root").mkdir()
    steps = [("make_clone", lambda: C.make_clone(src, c1, tmp_path / "clone")),
             ("leak_check", lambda: C.leak_check(tmp_path / "clone", [c2])),
             ("restore", lambda: W.restore(tpl, tmp_path / "root" / "clone", tmp_path / "root" / "cargo-home",
                                           "fx-01", head, run_root=tmp_path / "root",
                                           run_root_id=_root_id(tmp_path / "root"), survivor_writable=())),
             ("origin_urls", lambda: SPC.origin_urls(repos))]
    for name, step in steps:
        before = len(_logged(log))
        step()
        counts[name] = len(_logged(log)) - before
    assert all(n > 0 for n in counts.values()), counts
    bare = [a for a in _logged(log) if not _contains_run(a, SAFE_FLAGS)]
    assert bare == [], bare


# ---- static: no module but gitsafe names a git binary -----------------------------------------------------------

def _is_git_binary(node) -> bool:
    return isinstance(node, ast.Constant) and isinstance(node.value, str) and \
        (node.value == "git" or node.value.endswith("/git"))


def _git_literals(source: str) -> list[int]:
    """Line numbers where a git binary literal ("git", or a path ending in /git) is used as a call argument, an
    element of a list (an argv), the first element of a tuple (an argv as a tuple), or the value assigned to a name;
    and where a name GIT is assigned at all. Not flagged: "git" as a path component (Path(x) / "git") or a later
    tuple element (cargohome's CARGO_HOME_COPIES = ("registry", "git"))."""
    hits = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call):
            hits += [a.lineno for a in node.args if _is_git_binary(a)]
        elif isinstance(node, ast.List):
            hits += [e.lineno for e in node.elts if _is_git_binary(e)]
        elif isinstance(node, ast.Tuple) and node.elts and _is_git_binary(node.elts[0]):
            hits.append(node.lineno)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == "GIT" for t in targets) or _is_git_binary(node.value):
                hits.append(node.lineno)
    return sorted(set(hits))


def test_git_literal_detector_flags_argv_forms_only():
    # Proves the static check below is not vacuous: it flags an argv list, an argv tuple, a call argument and GIT /
    # binary-path assignments, and leaves "git" as a path component or a later tuple element alone.
    flagged = ('subprocess.run(["git", "-C", d])\nsubprocess.run(("git", "status"))\nshutil.which("git")\n'
               'GIT = G.GIT\nGIT_BIN = "/usr/bin/git"\n')
    assert _git_literals(flagged) == [1, 2, 3, 4, 5]
    assert _git_literals('p = Path(c) / "git"\nCOPIES = ("registry", "git")\nd = {"git": 1}\n') == []


def test_no_module_but_gitsafe_names_a_git_binary():
    # Proves every git call in rr/ and run.py goes through rr/gitsafe.py: no other harness module holds a git
    # binary literal in an argv, a call or an assignment, or assigns a GIT name.
    assert (HARNESS / "rr" / "gitsafe.py").is_file()
    files = [p for p in sorted((HARNESS / "rr").glob("*.py")) if p.name != "gitsafe.py"] + [HARNESS / "run.py"]
    found = {str(p.relative_to(HARNESS)): _git_literals(p.read_text()) for p in files}
    assert {k: v for k, v in found.items() if v} == {}


# ---- gitsafe.argv and gitsafe.run --------------------------------------------------------------------------------

def _overrides(names) -> list[str]:
    out = []
    for n in names:
        out += ["-c", f"filter.{n}.smudge=", "-c", f"filter.{n}.clean=", "-c", f"filter.{n}.process=",
                "-c", f"filter.{n}.required=false"]
    return out


@_integration_only
def test_argv_safe_flags_filter_overrides_and_no_dash_c_without_repo(tmp_path, monkeypatch):
    # Proves gitsafe.argv's shape: GIT, SAFE_FLAGS, an emptying override per filter driver configured in any scope
    # (each name once, here two in the repo's config and one in the global config), then -C repo and the args;
    # with repo=None no -C. gitsafe.run runs that argv and returns its text output.
    from rr import gitsafe as G
    assert G.GIT == "git"
    assert G.SAFE_FLAGS == SAFE_FLAGS
    home = tmp_path / "home"
    home.mkdir()
    gcfg = tmp_path / "global.gitconfig"
    gcfg.write_text("")
    env = _iso_env(home, gcfg)
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", env=env)
    cfg = repo / ".git" / "config"
    for key, val in (("filter.one.smudge", "x"), ("filter.one.clean", "y"), ("filter.two.process", "z")):
        subprocess.run([REAL_GIT, "config", "--file", str(cfg), key, val], env=env, check=True)
    subprocess.run([REAL_GIT, "config", "--file", str(gcfg), "filter.glob.smudge", "g"], env=env, check=True)
    _isolate(monkeypatch, home, gcfg)
    norepo = tmp_path / "norepo"
    norepo.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.chdir(norepo)

    names = G.filter_names(repo)
    assert sorted(names) == ["glob", "one", "two"], names
    assert G.argv(repo, "status") == ["git", *SAFE_FLAGS, *_overrides(names), "-C", str(repo), "status"]

    assert G.filter_names(None) == ["glob"]
    no_repo = G.argv(None, "config", "--file", "x", "--get", "k")
    assert no_repo == ["git", *SAFE_FLAGS, *_overrides(["glob"]), "config", "--file", "x", "--get", "k"]
    assert "-C" not in no_repo

    res = G.run(repo, "rev-parse", "--git-dir")
    assert res.returncode == 0 and res.stdout == ".git\n", res
    with pytest.raises(subprocess.CalledProcessError):
        G.run(repo, "rev-parse", "--verify", "no-such-ref", check=True)
