"""codeteam_jj + real jj/Git: team config, colocated repos and sparse workspaces.

All repositories, remotes, workspaces and JJ_CONFIG files are request-owned
children of the team's sandbox. The real HOME stays visible so the before/after
check catches a leak into ~/.config/jj rather than hiding it with a fake home.
"""

from contextlib import contextmanager
import fcntl
import importlib.util
import os
from pathlib import Path
import stat
import subprocess
import tempfile

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

TEAM_ROOT = Path.home() / "devlop" / "team-codeteam-jj"
JJ = "/opt/homebrew/bin/jj"
SOURCE = Path(__file__).resolve().parents[3] / "share" / "codeteam_jj.py"
SPEC = importlib.util.spec_from_file_location("codeteam_jj_real_tests", SOURCE)
jj_folders = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(jj_folders)


def _config_state(root):
    """Read entries without following symlinks or comparing read-induced atimes."""
    entries = {}

    def visit(path):
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            value = os.readlink(path)
        elif stat.S_ISREG(info.st_mode):
            value = path.read_bytes()
        else:
            value = None
        entries[str(path.relative_to(root))] = (
            info.st_mode, info.st_ino, info.st_mtime_ns, value,
        )
        if stat.S_ISDIR(info.st_mode):
            for child in sorted(path.iterdir()):
                visit(child)

    if root.exists() or root.is_symlink():
        visit(root)
    return entries


class Sandbox:
    def __init__(self, root):
        self.root = root
        self.repo = root / "repo"
        self.remote = root / "remote.git"
        self.config = root / "jj.toml"
        self.hooks = root / "empty-hooks"
        self.hooks.mkdir()
        self.seed = None

    def run(self, args, cwd=None):
        result = subprocess.run(
            args, cwd=cwd or self.repo, capture_output=True, text=True,
            stdin=subprocess.DEVNULL,
        )
        assert result.returncode == 0, (
            f"{args!r} exited {result.returncode}\n{result.stdout}\n{result.stderr}"
        )
        return result.stdout.strip()

    def git(self, *args, cwd=None):
        return self.run([
            "git", "-c", "user.name=Integration Git Seeder",
            "-c", "user.email=jj-integration@example.invalid",
            "-c", "commit.gpgSign=false", "-c", f"core.hooksPath={self.hooks}",
            *args,
        ], cwd=cwd)

    def jj(self, *args, cwd=None):
        # Inspection/setup commands also use the team's file, never config set.
        assert os.environ["JJ_CONFIG"] == str(self.config)
        return self.run([
            JJ, "--no-pager", "--color", "never",
            "--config", 'ui.editor="false"', *args,
        ], cwd=cwd)

    def initialize(self):
        assert jj_folders.setup_repo(self.repo, config=self.config, base="main") is True
        self.jj("bookmark", "create", "zone-test", "-r", "main")

    def commit_id(self, revision="@", *, cwd=None):
        return self.jj("log", "--no-graph", "-r", revision, "-T", "commit_id", cwd=cwd)

    def worktrees(self):
        return {
            line.removeprefix("worktree ")
            for line in self.git("worktree", "list", "--porcelain").splitlines()
            if line.startswith("worktree ")
        }


@pytest.fixture
def sandbox(monkeypatch):
    user_config = Path.home() / ".config" / "jj"
    before = _config_state(user_config)
    try:
        with tempfile.TemporaryDirectory(
            dir=TEAM_ROOT / "sandbox", prefix="jj-folders-integration-",
        ) as folder:
            box = Sandbox(Path(folder).resolve())
            # Do not inherit a live team's repository/config overrides. HOME is
            # deliberately untouched; only Git's global config is isolated.
            for key in list(os.environ):
                if key.startswith(("GIT_", "JJ_")):
                    monkeypatch.delenv(key)
            git_config = box.root / "git-global"
            git_config.write_text("")
            monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(git_config))
            monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
            monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
            monkeypatch.setenv("JJ_CONFIG", str(box.config))
            monkeypatch.setenv("LC_ALL", "C")
            assert jj_folders.write_config(
                box.config, user_name='Integration "JJ" Tester',
                user_email="jj-integration@example.invalid",
            ) is True
            box.git("init", "--bare", "-b", "main", str(box.remote), cwd=box.root)
            box.git("init", "-b", "main", str(box.repo), cwd=box.root)
            files = {
                "zone/src/widget.py": "VALUE = 'seed'\n",
                "zone/deps/helper.py": "HELPER = 'dependency'\n",
                "other/hidden.txt": "other zone\n",
                "docs/design.md": "unrelated design\n",
                "Makefile": "all:\n\t@true\n",
            }
            for name, text in files.items():
                path = box.repo / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
            box.git("add", ".")
            box.git("commit", "-m", "seed sparse workspace fixtures")
            box.git("remote", "add", "origin", str(box.remote))
            box.git("push", "-u", "origin", "main")
            box.seed = box.git("rev-parse", "HEAD")
            yield box
    finally:
        assert _config_state(user_config) == before, (
            "real-jj integration changed ~/.config/jj (R-27)"
        )


def test_setup_repo_joins_real_jj_git_and_bare_remote_and_reruns_safely(sandbox):
    box = sandbox
    assert jj_folders.require_version(box.repo, config=box.config) == (0, 47, 1)
    assert jj_folders.setup_repo(box.repo, config=box.config, base="main") is True
    assert (box.repo / ".jj").is_dir()
    assert (box.repo / ".git").is_dir()
    assert box.commit_id("main") == box.seed
    assert box.git("rev-parse", "refs/heads/main") == box.seed

    pending = box.repo / "zone/src/pending.py"
    pending.write_text("PENDING = 'preserved'\n")
    working_commit = box.commit_id()
    assert jj_folders.setup_repo(box.repo, config=box.config, base="main") is False
    assert box.commit_id() == working_commit
    assert box.commit_id("main") == box.seed
    assert pending.read_text() == "PENDING = 'preserved'\n"

    # A push without --allow-new proves setup registered remote tracking, not
    # merely that the imported remote bookmark was visible in a listing.
    box.jj("describe", "-m", "publish through the tracked main bookmark")
    box.jj("bookmark", "set", "main", "-r", "@")
    published = box.commit_id("main")
    box.jj("git", "push", "--bookmark", "main")
    assert box.git("--git-dir", str(box.remote), "rev-parse", "refs/heads/main") == published
    assert box.git("--git-dir", str(box.remote), "show", "main:zone/src/pending.py") == (
        "PENDING = 'preserved'"
    )


def test_write_config_is_consumed_by_real_jj_and_controls_snapshot_tracking(sandbox):
    box = sandbox
    options = dict(
        user_name='Integration "JJ" Tester', user_email="jj-integration@example.invalid",
        auto_track=("zone/src/**", "zone/deps/**", "Makefile"),
    )
    assert jj_folders.write_config(box.config, **options) is True
    original = box.config.read_bytes()
    inode = box.config.stat().st_ino
    assert stat.S_IMODE(box.config.stat().st_mode) == 0o600
    assert jj_folders.write_config(box.config, **options) is False
    assert box.config.read_bytes() == original
    assert box.config.stat().st_ino == inode
    box.initialize()
    assert box.jj("config", "get", "user.name") == 'Integration "JJ" Tester'
    assert box.jj("config", "get", "user.email") == "jj-integration@example.invalid"
    assert box.jj("config", "get", "snapshot.auto-update-stale") == "true"
    assert box.jj("config", "get", "merge-tools.union.program") == "sh"

    (box.repo / "zone/src/new.py").write_text("NEW = 'tracked'\n")
    (box.repo / "generated.bin").write_text("do not auto-track\n")
    tracked = set(box.jj("file", "list").splitlines())
    assert "zone/src/new.py" in tracked
    assert "generated.bin" not in tracked
    assert (box.repo / "generated.bin").read_text() == "do not auto-track\n"

    options["user_email"] = "changed@example.invalid"
    assert jj_folders.write_config(box.config, **options) is True
    assert box.jj("config", "get", "user.email") == "changed@example.invalid"


def test_add_zone_folder_joins_jj_sparse_checkout_and_git_worktree(sandbox):
    box = sandbox
    box.initialize()
    zone = box.root / "zone-folder"
    paths = ["zone/src", "zone/deps", "Makefile"]
    jj_folders.add_zone_folder(
        box.repo, zone, "zone-folder", "zone-test", paths, config=box.config,
    )
    assert (zone / "zone/src/widget.py").read_text() == "VALUE = 'seed'\n"
    assert (zone / "zone/deps/helper.py").read_text() == "HELPER = 'dependency'\n"
    assert (zone / "Makefile").read_text() == "all:\n\t@true\n"
    assert not (zone / "other").exists()
    assert not (zone / "docs").exists()
    assert box.commit_id("@-", cwd=zone) == box.seed
    assert str(zone) in box.worktrees()
    assert set(box.jj("sparse", "list", cwd=zone).splitlines()) == set(paths)

    # A duplicate creation must fail without replacing or losing pending work.
    (zone / "zone/src/widget.py").write_text("VALUE = 'zone pending'\n")
    pending = box.commit_id(cwd=zone)
    with pytest.raises(jj_folders.JjError, match="workspace add"):
        jj_folders.add_zone_folder(
            box.repo, zone, "zone-folder", "zone-test", paths, config=box.config,
        )
    assert (zone / "zone/src/widget.py").read_text() == "VALUE = 'zone pending'\n"
    assert box.commit_id(cwd=zone) == pending


def test_add_request_folder_uses_newest_zone_bookmark_with_narrower_sparse_paths(sandbox):
    box = sandbox
    box.initialize()
    zone = box.root / "zone-folder"
    jj_folders.add_zone_folder(
        box.repo, zone, "zone-folder", "zone-test", ["zone", "Makefile"], config=box.config,
    )
    (zone / "zone/src/widget.py").write_text("VALUE = 'newer zone work'\n")
    box.jj("describe", "-m", "newer zone work", cwd=zone)
    box.jj("bookmark", "set", "zone-test", "-r", "@", cwd=zone)
    newest = box.commit_id("zone-test", cwd=zone)
    assert newest != box.seed

    request = box.root / "request-folder"
    jj_folders.add_request_folder(
        box.repo, zone, request, "request-folder", "zone-test",
        ["zone/src", "Makefile"], config=box.config,
    )
    assert box.commit_id("@-", cwd=request) == newest
    assert (request / "zone/src/widget.py").read_text() == "VALUE = 'newer zone work'\n"
    assert (request / "Makefile").is_file()
    assert not (request / "zone/deps").exists()
    assert not (request / "other").exists()
    assert not (request / "docs").exists()
    assert (zone / "zone/deps/helper.py").read_text() == "HELPER = 'dependency'\n"
    assert box.commit_id("main") == box.seed
    assert str(request) in box.worktrees()


def test_remove_folder_joins_jj_workspace_removal_and_git_worktree_cleanup(sandbox):
    box = sandbox
    box.initialize()
    zone = box.root / "zone-folder"
    request = box.root / "request-folder"
    jj_folders.add_zone_folder(
        box.repo, zone, "zone-folder", "zone-test", ["zone"], config=box.config,
    )
    jj_folders.add_request_folder(
        box.repo, zone, request, "request-folder", "zone-test", ["zone/src"],
        config=box.config,
    )
    assert str(request) in box.worktrees()
    jj_folders.remove_folder(zone, "request-folder", config=box.config)
    assert not request.exists()
    assert str(request) not in box.worktrees()
    assert "request-folder" not in box.jj("workspace", "list")
    assert (zone / "zone/src/widget.py").read_text() == "VALUE = 'seed'\n"
    assert box.git("show", "main:zone/src/widget.py") == "VALUE = 'seed'"

    # jj 0.47.1 treats removing an already absent workspace as a safe no-op.
    surviving_commit = box.commit_id(cwd=zone)
    surviving_workspaces = box.jj("workspace", "list")
    jj_folders.remove_folder(zone, "request-folder", config=box.config)
    assert box.jj("workspace", "list") == surviving_workspaces
    assert box.commit_id(cwd=zone) == surviving_commit
    assert not request.exists()
    assert (zone / "zone/src/widget.py").read_text() == "VALUE = 'seed'\n"
    assert str(zone) in box.worktrees()

    jj_folders.remove_folder(box.repo, "zone-folder", config=box.config)
    assert not zone.exists()
    assert str(zone) not in box.worktrees()
    assert "zone-folder" not in box.jj("workspace", "list")
    assert (box.repo / ".jj").is_dir()
    assert box.git("show", "main:zone/src/widget.py") == "VALUE = 'seed'"


@pytest.fixture
def zone_and_request(sandbox):
    box = sandbox
    box.initialize()
    zone = box.root / "zone-folder"
    request = box.root / "request-folder"
    jj_folders.add_zone_folder(
        box.repo, zone, "zone-folder", "zone-test", ["zone"], config=box.config,
    )
    jj_folders.add_request_folder(
        box.repo, zone, request, "request-folder", "zone-test", ["zone"],
        config=box.config,
    )
    return box, zone, request


def _record(box, folder, bookmark, message):
    box.jj("describe", "-m", message, cwd=folder)
    box.jj("bookmark", "set", bookmark, "-r", "@", cwd=folder)
    return box.commit_id(bookmark, cwd=folder)


def test_join_joins_real_jj_rebase_and_bookmark_only_after_retest(zone_and_request):
    box, zone, request = zone_and_request
    (request / "zone/src/requested.py").write_text("REQUESTED = 'request work'\n")
    original_request = _record(box, request, "request-tip", "request work")
    (zone / "zone/src/widget.py").write_text("VALUE = 'new zone work'\n")
    zone_tip = _record(box, zone, "zone-test", "advance zone independently")

    moved = jj_folders.join(
        box.repo, request, "request-tip", "zone-test", config=box.config,
    )
    assert moved.status == "moved"
    assert moved.conflicts == {}
    rebased_request = box.commit_id("request-tip", cwd=request)
    assert rebased_request != original_request
    assert box.commit_id("request-tip-", cwd=request) == zone_tip
    assert box.commit_id("zone-test", cwd=request) == zone_tip
    assert (request / "zone/src/widget.py").read_text() == "VALUE = 'new zone work'\n"
    assert (request / "zone/src/requested.py").read_text() == "REQUESTED = 'request work'\n"

    # The caller's next join represents G1 having passed on the rebased request.
    joined = jj_folders.join(
        box.repo, request, "request-tip", "zone-test", config=box.config,
    )
    assert joined.status == "joined"
    assert joined.conflicts == {}
    assert box.commit_id("zone-test", cwd=request) == rebased_request
    assert box.git("show", f"{rebased_request}:zone/src/widget.py") == "VALUE = 'new zone work'"
    assert box.git("show", f"{rebased_request}:zone/src/requested.py") == "REQUESTED = 'request work'"
    assert box.commit_id("main@origin") == box.seed


def test_join_records_real_jj_conflict_and_does_not_advance_zone(zone_and_request):
    box, zone, request = zone_and_request
    (request / "zone/src/widget.py").write_text("VALUE = 'request side'\n")
    _record(box, request, "request-tip", "conflicting request")
    (zone / "zone/src/widget.py").write_text("VALUE = 'zone side'\n")
    zone_tip = _record(box, zone, "zone-test", "conflicting zone")

    moved = jj_folders.join(
        box.repo, request, "request-tip", "zone-test", config=box.config,
    )
    conflict_commit = box.commit_id("request-tip", cwd=request)
    assert moved.status == "moved"
    assert moved.conflicts == {conflict_commit: ("zone/src/widget.py",)}
    assert box.jj("log", "--no-graph", "-r", "request-tip", "-T", "conflict", cwd=request) == "true"
    assert "zone/src/widget.py" in box.jj("resolve", "--list", "-r", conflict_commit, cwd=request)
    materialized = (request / "zone/src/widget.py").read_text()
    assert "request side" in materialized
    assert "zone side" in materialized

    refused = jj_folders.join(
        box.repo, request, "request-tip", "zone-test", config=box.config,
    )
    assert refused.status == "conflicted"
    assert refused.conflicts == {conflict_commit: ("zone/src/widget.py",)}
    assert box.commit_id("zone-test", cwd=request) == zone_tip
    assert box.commit_id("request-tip", cwd=request) == conflict_commit


@contextmanager
def _nonblocking_exclusive(path):
    # Default acquisition waits (§5.1). A real LOCK_NB probe through the public
    # lock hook proves exclusion without sleeps, timeouts or a timing assertion.
    with path.open("a") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


@pytest.mark.parametrize("operation", ["join", "squash"])
def test_zit_lock_joins_real_flock_and_jj_mutation_exclusion(zone_and_request, operation):
    box, zone, request = zone_and_request
    (request / "zone/src/requested.py").write_text("REQUESTED = 'pending'\n")
    request_tip = _record(box, request, "request-tip", "pending request")
    (zone / "zone/src/widget.py").write_text("VALUE = 'pending zone'\n")
    zone_tip = _record(box, zone, "zone-test", "pending zone")

    def attempt():
        if operation == "join":
            return jj_folders.join(
                box.repo, request, "request-tip", "zone-test", config=box.config,
                lock=_nonblocking_exclusive,
            )
        return jj_folders.squash(
            box.repo, zone, "main@origin", "zone-test", "pending squash",
            config=box.config, lock=_nonblocking_exclusive,
        )

    with jj_folders.zit_lock(box.repo, "zone-test"):
        with pytest.raises(BlockingIOError):
            attempt()
        assert box.commit_id("zone-test", cwd=zone) == zone_tip
        assert box.commit_id("request-tip", cwd=request) == request_tip
        assert not (box.repo / ".jj/codeteam-squash-zone-test").exists()

    # Closing the real lock releases exclusion, so the same operation can run.
    result = attempt()
    if operation == "join":
        assert result.status == "moved"
        assert result.conflicts == {}
        assert box.commit_id("request-tip-", cwd=request) == zone_tip
    else:
        assert result.conflicted is False
        assert box.commit_id("zone-test", cwd=zone) == result.commit_id
    assert (request / "zone/src/requested.py").read_text() == "REQUESTED = 'pending'\n"


def test_squash_joins_real_jj_history_zone_workspace_and_single_outstanding_record(zone_and_request):
    box, zone, request = zone_and_request
    (zone / "zone/src/widget.py").write_text("VALUE = 'first zone commit'\n")
    _record(box, zone, "zone-test", "first zone commit")
    box.jj("new", "zone-test", cwd=zone)
    (zone / "zone/deps/helper.py").write_text("HELPER = 'second zone commit'\n")
    _record(box, zone, "zone-test", "second zone commit")

    result = jj_folders.squash(
        box.repo, zone, "main@origin", "zone-test", "combined zone work", config=box.config,
    )
    assert result.conflicted is False
    assert box.commit_id("zone-test", cwd=zone) == result.commit_id
    assert box.commit_id("zone-test-", cwd=zone) == box.seed
    assert box.commit_id("@-", cwd=zone) == result.commit_id
    assert box.jj("log", "--no-graph", "-r", "main@origin..zone-test", "-T", 'commit_id ++ "\n"', cwd=zone) == result.commit_id
    assert box.jj("log", "--no-graph", "-r", "zone-test", "-T", "change_id", cwd=zone) == result.change_id
    assert box.jj("log", "--no-graph", "-r", "zone-test", "-T", "description", cwd=zone) == "combined zone work"
    assert box.git("show", f"{result.commit_id}:zone/src/widget.py") == "VALUE = 'first zone commit'"
    assert box.git("show", f"{result.commit_id}:zone/deps/helper.py") == "HELPER = 'second zone commit'"
    assert (zone / "zone/src/widget.py").read_text() == "VALUE = 'first zone commit'\n"
    assert (zone / "zone/deps/helper.py").read_text() == "HELPER = 'second zone commit'\n"
    state = box.repo / ".jj/codeteam-squash-zone-test"
    assert state.read_text() == result.change_id + "\n"

    # S-2 also refuses another squash when newer zone work is already present.
    (zone / "zone/src/later.py").write_text("LATER = 'keep while squash is out'\n")
    later_tip = _record(box, zone, "zone-test", "later zone work")
    with pytest.raises(jj_folders.JjError, match="already has a squash out"):
        jj_folders.squash(
            box.repo, zone, "main@origin", "zone-test", "second squash", config=box.config,
        )
    assert box.commit_id("zone-test", cwd=zone) == later_tip
    assert box.commit_id(result.change_id, cwd=zone) == result.commit_id
    assert state.read_text() == result.change_id + "\n"
    assert (zone / "zone/src/later.py").read_text() == "LATER = 'keep while squash is out'\n"
    assert box.commit_id("main@origin") == box.seed
    assert (request / "zone/src/widget.py").read_text() == "VALUE = 'seed'\n"


def test_show_and_unchanged_since_join_real_jj_change_identity_and_edited_diff(zone_and_request):
    box, zone, _request = zone_and_request
    (zone / "zone/src/widget.py").write_text("VALUE = 'approved work'\n")
    _record(box, zone, "zone-test", "work for approval")
    squash = jj_folders.squash(
        box.repo, zone, "main@origin", "zone-test", "reviewable work", config=box.config,
    )
    shown = jj_folders.show(zone, squash.change_id, config=box.config)
    assert "zone/src/widget.py" in shown
    assert "approved work" in shown
    assert jj_folders.unchanged_since(zone, squash.change_id, squash.commit_id, config=box.config) is True
    assert jj_folders.show(zone, squash.change_id, approved=squash.commit_id, config=box.config).strip() == ""

    box.jj("edit", squash.change_id, cwd=zone)
    (zone / "zone/src/widget.py").write_text("VALUE = 'edited after approval'\n")
    edited_commit = box.commit_id(cwd=zone)
    assert edited_commit != squash.commit_id
    assert box.jj("log", "--no-graph", "-r", "@", "-T", "change_id", cwd=zone) == squash.change_id
    assert jj_folders.unchanged_since(zone, squash.change_id, squash.commit_id, config=box.config) is False
    delta = jj_folders.show(zone, squash.change_id, approved=squash.commit_id, config=box.config)
    assert "zone/src/widget.py" in delta
    assert "approved work" in delta
    assert "edited after approval" in delta

    # Restore the approved content and description, then exercise S-3's actual
    # case: a rebase over unrelated work changes the commit but not its interdiff.
    (zone / "zone/src/widget.py").write_text("VALUE = 'approved work'\n")
    restored = box.commit_id(cwd=zone)
    assert box.git("rev-parse", f"{restored}^{{tree}}") == box.git("rev-parse", f"{squash.commit_id}^{{tree}}")
    assert jj_folders.unchanged_since(zone, squash.change_id, squash.commit_id, config=box.config) is True
    box.jj("new", "main@origin")
    (box.repo / "other/hidden.txt").write_text("unrelated published work\n")
    new_base = _record(box, box.repo, "review-base", "unrelated published work")
    box.jj("rebase", "-r", squash.change_id, "-o", "review-base", cwd=zone)
    assert box.commit_id(squash.change_id, cwd=zone) != squash.commit_id
    assert box.commit_id(f"{squash.change_id}-", cwd=zone) == new_base
    assert jj_folders.unchanged_since(zone, squash.change_id, squash.commit_id, config=box.config) is True
    assert jj_folders.show(zone, squash.change_id, approved=squash.commit_id, config=box.config).strip() == ""

    # jj 0.47.1 interdiff includes description edits too; those need approval.
    box.jj("describe", "-m", "same files, edited description", cwd=zone)
    assert jj_folders.unchanged_since(zone, squash.change_id, squash.commit_id, config=box.config) is False
    message_delta = jj_folders.show(zone, squash.change_id, approved=squash.commit_id, config=box.config)
    assert "reviewable work" in message_delta
    assert "same files, edited description" in message_delta


@pytest.mark.parametrize("conflicting", [False, True], ids=["clean", "conflicted"])
def test_would_merge_joins_real_jj_merge_and_abandon_without_moving_integration(zone_and_request, conflicting):
    box, zone, _request = zone_and_request
    (zone / "zone/src/widget.py").write_text("VALUE = 'squashed zone side'\n")
    _record(box, zone, "zone-test", "zone work")
    squash = jj_folders.squash(
        box.repo, zone, "main@origin", "zone-test", "zone squash", config=box.config,
    )
    box.jj("new", "main@origin")
    path = "zone/src/widget.py" if conflicting else "other/hidden.txt"
    (box.repo / path).write_text("VALUE = 'integration side'\n")
    integration_tip = _record(box, box.repo, "integration", "independent integration work")
    working_tip = box.commit_id()
    visible_before = set(box.jj("log", "--no-graph", "-r", "all()", "-T", 'commit_id ++ "\n"').splitlines())

    check = jj_folders.would_merge(
        box.repo, "integration", squash.change_id, "trial merge only", config=box.config,
    )
    assert check.clean is (not conflicting)
    assert check.paths == (("zone/src/widget.py",) if conflicting else ())
    assert box.commit_id("integration") == integration_tip
    assert box.commit_id() == working_tip
    assert box.commit_id(squash.change_id) == squash.commit_id
    assert box.commit_id("zone-test") == squash.commit_id
    assert box.commit_id("main@origin") == box.seed
    assert (box.repo / path).read_text() == "VALUE = 'integration side'\n"
    visible_after = set(box.jj("log", "--no-graph", "-r", "all()", "-T", 'commit_id ++ "\n"').splitlines())
    assert visible_after == visible_before
