"""codeteam_jj + real jj/Git: team config, colocated repos and sparse workspaces.

All repositories, remotes, workspaces, JJ_CONFIG files and the XDG_CONFIG_HOME
folder jj keeps per-repo config in are request-owned children of the team's
sandbox. The real HOME stays visible so a leak into ~/.config/jj shows rather
than hiding behind a fake home. The check compares ~/.config/jj/config.toml and
the repos entries naming the sandbox, not the whole folder: other teams' jj
writes its own registry entries there while a test runs. These are integration
tests: they drive real jj and real Git in the sandbox (the sandbox fixture inits
and pushes real repos), so they run in the integration group.
"""

from contextlib import contextmanager, nullcontext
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
# 300 s: each git or jj call works on a sandbox repo of a few commits and returns in seconds, so the bound leaves a
# busy machine room many times over; it is there to end a call that never returns.
RUN_BOUND = 300
SOURCE = Path(__file__).resolve().parents[3] / "share" / "codeteam_jj.py"
SPEC = importlib.util.spec_from_file_location("codeteam_jj_real_tests", SOURCE)
jj_folders = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(jj_folders)
STATE_SOURCE = Path(__file__).resolve().parents[3] / "tests" / "integration" / "jj_user_config_state.py"
STATE_SPEC = importlib.util.spec_from_file_location("jj_user_config_state_real_tests", STATE_SOURCE)
jj_state = importlib.util.module_from_spec(STATE_SPEC)
STATE_SPEC.loader.exec_module(jj_state)


@contextmanager
def _user_config_kept(user_config, sandbox_root):
    """Fail if the block changes config.toml or a repos entry naming the sandbox."""
    before = jj_state.jj_user_config_state(user_config, [sandbox_root])
    try:
        yield
    finally:
        assert jj_state.jj_user_config_state(user_config, [sandbox_root]) == before, (
            f"real-jj integration changed {user_config / 'config.toml'} or its repos "
            f"entries for {sandbox_root} (R-27)"
        )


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
        try:
            result = subprocess.run(
                args, cwd=cwd or self.repo, capture_output=True, text=True,
                stdin=subprocess.DEVNULL, timeout=RUN_BOUND,
            )
        except subprocess.TimeoutExpired:
            pytest.fail(f"{args!r} did not return within {RUN_BOUND} s")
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
        assert os.environ["XDG_CONFIG_HOME"] == str(self.config.parent / jj_folders.CONFIG_HOME)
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
    with tempfile.TemporaryDirectory(
        dir=TEAM_ROOT / "sandbox", prefix="jj-folders-integration-",
    ) as folder:
        root = Path(folder).resolve()
        with _user_config_kept(Path.home() / ".config" / "jj", root):
            box = Sandbox(root)
            # Do not inherit a live team's repository/config overrides. HOME is
            # deliberately untouched; only Git's global config and jj's
            # per-repo config folder are isolated.
            for key in list(os.environ):
                if key.startswith(("GIT_", "JJ_")):
                    monkeypatch.delenv(key)
            git_config = box.root / "git-global"
            git_config.write_text("")
            monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(git_config))
            monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
            monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
            monkeypatch.setenv("JJ_CONFIG", str(box.config))
            monkeypatch.setenv(
                "XDG_CONFIG_HOME", str(box.config.parent / jj_folders.CONFIG_HOME),
            )
            monkeypatch.setenv("LC_ALL", "C")
            assert jj_folders.write_config(
                box.config, user_name='Integration "JJ" Tester',
                user_email="jj-integration@example.invalid", base_bookmark="main",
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
        base_bookmark="main", auto_track=("zone/src/**", "zone/deps/**", "Makefile"),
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
    assert box.jj("config", "get", 'revset-aliases."immutable_heads()"') == 'present(trunk()) | tags() | bookmarks(exact:"main") | remote_bookmarks(exact:"main")'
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


@pytest.mark.parametrize("auto_track", [(), ("*.json",)], ids=["no-globs", "json-glob"])
def test_write_config_excludes_test_records_from_real_jj_tracking(sandbox, auto_track):
    box = sandbox
    jj_folders.write_config(
        box.config, user_name='Integration "JJ" Tester', user_email="jj-integration@example.invalid",
        base_bookmark="main", auto_track=auto_track,
    )
    box.initialize()
    for name in (".test-record.json", ".test-record-0a1b.json", "keep.json"):
        (box.repo / name).write_text("{}\n")
    tracked = set(box.jj("file", "list").splitlines())
    assert "keep.json" in tracked
    assert not {".test-record.json", ".test-record-0a1b.json"} & tracked


def test_write_config_joins_real_git_remote_bookmarks_to_jj_immutable_heads(sandbox) -> None:
    box = sandbox
    base = "develop/1.1.x"
    box.git("checkout", "-b", base)
    (box.repo / "zone/src/widget.py").write_text("VALUE = 'non-main base'\n")
    box.git("add", "zone/src/widget.py")
    box.git("commit", "-m", "base above main")
    base_commit = box.git("rev-parse", "HEAD")
    box.git("checkout", "-b", "zone/x")
    (box.repo / "zone/src/widget.py").write_text("VALUE = 'zone work'\n")
    box.git("add", "zone/src/widget.py")
    box.git("commit", "-m", "zone work above base")
    zone_commit = box.git("rev-parse", "HEAD")
    box.git("push", "origin", base, "zone/x")

    assert jj_folders.write_config(
        box.config, user_name="Integration JJ Tester",
        user_email="jj-integration@example.invalid", base_bookmark=base,
    ) is True
    assert jj_folders.setup_repo(box.repo, config=box.config, base=base) is True
    box.jj("bookmark", "forget", base)

    # Distinct commits keep trunk or a local base from masking a missing remote rule.
    assert len({box.seed, base_commit, zone_commit}) == 3
    assert box.commit_id("trunk()") == box.seed
    assert box.commit_id('bookmarks(exact:"develop/1.1.x")') == ""
    assert box.commit_id("develop/1.1.x@origin") == base_commit
    assert box.commit_id("zone/x@origin") == zone_commit
    assert box.commit_id("develop/1.1.x@origin & immutable()") == base_commit
    assert box.commit_id("zone/x@origin & immutable()") == ""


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
    # lock hook proves exclusion without a sleep, a wait or a timing assertion: it fails at once when held.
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


@pytest.fixture
def zone_only(sandbox):
    box = sandbox
    box.initialize()
    zone = box.root / "zone-folder"
    jj_folders.add_zone_folder(
        box.repo, zone, "zone-folder", "zone-test", ["zone", "docs"], config=box.config,
    )
    return box, zone


def _advance_local_base(box, path="other/hidden.txt", text="published work\n"):
    """Create an independently published local base; the bare remote stays put."""
    expected = box.commit_id("main")
    box.jj("new", "main")
    (box.repo / path).write_text(text)
    tip = _record(box, box.repo, "integration", "independent published work")
    assert jj_folders.publish(
        box.repo, "main", "integration", expected, config=box.config,
    ) == tip
    return tip


def test_rework_joins_real_jj_squash_identity_later_history_and_unsaved_workspace(zone_only):
    box, zone = zone_only
    (zone / "zone/src/widget.py").write_text("VALUE = 'first squash'\n")
    _record(box, zone, "zone-test", "first zone work")
    original = jj_folders.squash(
        box.repo, zone, "main", "zone-test", "reviewable squash", config=box.config,
    )
    (zone / "zone/deps/helper.py").write_text("HELPER = 'folded later'\n")
    _record(box, zone, "zone-test", "later completed work")
    box.jj("new", "zone-test", cwd=zone)
    (zone / "zone/src/wip.py").write_text("WIP = 'unsaved and separate'\n")

    result = jj_folders.rework(
        box.repo, zone, "main", "zone-test", config=box.config,
    )
    assert result.change_id == original.change_id
    assert result.commit_id != original.commit_id
    assert result.conflicted is False
    assert box.commit_id("zone-test", cwd=zone) == result.commit_id
    assert box.commit_id("zone-test-", cwd=zone) == box.seed
    assert box.commit_id("@-", cwd=zone) == result.commit_id
    assert box.jj("log", "--no-graph", "-r", "main..zone-test", "-T", 'commit_id ++ "\n"', cwd=zone) == result.commit_id
    assert box.git("show", f"{result.commit_id}:zone/src/widget.py") == "VALUE = 'first squash'"
    assert box.git("show", f"{result.commit_id}:zone/deps/helper.py") == "HELPER = 'folded later'"
    assert "zone/src/wip.py" not in box.git("ls-tree", "-r", "--name-only", result.commit_id).splitlines()
    assert (zone / "zone/src/wip.py").read_text() == "WIP = 'unsaved and separate'\n"
    assert (box.repo / ".jj/codeteam-squash-zone-test").read_text() == original.change_id + "\n"
    with pytest.raises(jj_folders.JjError, match="nothing to fold"):
        jj_folders.rework(box.repo, zone, "main", "zone-test", config=box.config)
    assert box.commit_id("zone-test", cwd=zone) == result.commit_id
    assert (zone / "zone/src/wip.py").read_text() == "WIP = 'unsaved and separate'\n"


@pytest.mark.parametrize("scenario", ["clean", "conflicted", "union", "mixed"])
def test_land_joins_real_jj_merge_git_union_attributes_and_integration_bookmark(zone_only, scenario):
    box, zone = zone_only
    union = scenario in {"union", "mixed"}
    conflicting = scenario in {"conflicted", "mixed"}
    (box.repo / ".git/info/attributes").write_text("docs/design.md merge=union\n")
    (zone / "zone/src/widget.py").write_text("VALUE = 'zone side'\n")
    if union:
        (zone / "docs/design.md").write_text("unrelated design\nzone decision\n")
    _record(box, zone, "zone-test", "zone work for landing")
    squash = jj_folders.squash(
        box.repo, zone, "main", "zone-test", "landing squash", config=box.config,
    )
    box.jj("new", "main")
    (box.repo / "other/hidden.txt").write_text("independent integration work\n")
    if conflicting:
        (box.repo / "zone/src/widget.py").write_text("VALUE = 'integration side'\n")
    if union:
        (box.repo / "docs/design.md").write_text("unrelated design\nintegration decision\n")
    before = _record(box, box.repo, "integration", "independent integration work")
    working_before = box.commit_id()
    visible_before = box.jj("log", "--no-graph", "-r", "all()", "-T", 'commit_id ++ "\n"')

    result = jj_folders.land(
        box.repo, box.repo, "integration", squash.change_id, "land zone squash",
        config=box.config,
    )
    assert result.landed is (not conflicting)
    assert result.resolved == (("docs/design.md",) if union else ())
    assert result.conflicts == (("zone/src/widget.py",) if conflicting else ())
    assert box.commit_id("zone-test") == squash.commit_id
    assert box.commit_id("main") == box.seed
    if conflicting:
        assert result.position is None
        assert box.commit_id("integration") == before
        assert box.commit_id() == working_before
        assert (box.repo / "zone/src/widget.py").read_text() == "VALUE = 'integration side'\n"
        assert box.jj("log", "--no-graph", "-r", "all()", "-T", 'commit_id ++ "\n"') == visible_before
    else:
        assert result.position != before
        assert box.commit_id("integration") == result.position
        assert box.commit_id("@-") == result.position
        assert set(box.git("rev-list", "--parents", "-n", "1", result.position).split()[1:]) == {before, squash.commit_id}
        assert box.git("show", f"{result.position}:zone/src/widget.py") == "VALUE = 'zone side'"
        assert box.git("show", f"{result.position}:other/hidden.txt") == "independent integration work"
        assert box.jj("log", "--no-graph", "-r", "integration", "-T", "conflict") == "false"
        if union:
            assert (box.repo / "docs/design.md").read_text() == (
                "unrelated design\nintegration decision\nzone decision\n"
            )


def test_reset_integration_joins_real_jj_bookmark_workspace_and_stale_merge_abandonment(zone_only):
    box, zone = zone_only
    (zone / "zone/src/widget.py").write_text("VALUE = 'keep squash'\n")
    _record(box, zone, "zone-test", "zone work")
    squash = jj_folders.squash(
        box.repo, zone, "main", "zone-test", "retain this squash", config=box.config,
    )
    box.jj("new", "main")
    (box.repo / "other/hidden.txt").write_text("unvalidated integration work\n")
    _record(box, box.repo, "integration", "integration before gate")
    landed = jj_folders.land(
        box.repo, box.repo, "integration", squash.change_id, "merge before failed gate",
        config=box.config,
    )
    assert landed.landed is True
    stale_change = box.jj("log", "--no-graph", "-r", "integration", "-T", "change_id")

    reset = jj_folders.reset_integration(box.repo, "integration", "main", config=box.config)
    assert reset == box.seed
    assert box.commit_id("integration") == box.seed
    assert box.commit_id("@-") == box.seed
    assert box.jj("log", "--no-graph", "-r", f"present({stale_change})", "-T", "commit_id") == ""
    assert box.commit_id(squash.change_id) == squash.commit_id
    assert box.commit_id("zone-test") == squash.commit_id
    assert (zone / "zone/src/widget.py").read_text() == "VALUE = 'keep squash'\n"
    assert (box.repo / "other/hidden.txt").read_text() == "other zone\n"


def test_publish_joins_real_jj_conditional_local_bookmark_and_unpushed_git_remote(sandbox):
    box = sandbox
    box.initialize()
    first = _advance_local_base(box)
    assert first != box.seed
    assert box.commit_id("main") == first
    assert box.git("rev-parse", "refs/heads/main") == first
    assert box.git("--git-dir", str(box.remote), "rev-parse", "refs/heads/main") == box.seed
    assert box.commit_id("main@origin") == box.seed
    box.jj("new", "integration")
    (box.repo / "other/hidden.txt").write_text("second integration candidate\n")
    second = _record(box, box.repo, "integration", "second integration candidate")
    working = box.commit_id()

    with pytest.raises(jj_folders.PublishRefused) as refused:
        jj_folders.publish(box.repo, "main", "integration", box.seed, config=box.config)
    assert refused.value.base == "main"
    assert refused.value.expected == box.seed
    assert refused.value.position == first
    assert box.commit_id("main") == first
    assert box.commit_id("integration") == second
    assert box.commit_id() == working
    assert (box.repo / "other/hidden.txt").read_text() == "second integration candidate\n"
    assert box.git("--git-dir", str(box.remote), "rev-parse", "refs/heads/main") == box.seed


def test_try_exclusive_joins_real_flock_contention_and_release_even_after_exception(sandbox):
    path = sandbox.root / "exclusive.lock"
    with _nonblocking_exclusive(path):
        with jj_folders._try_exclusive(path) as held:
            assert held is False
        # A failed probe must not release another open file's lock.
        with pytest.raises(BlockingIOError):
            with _nonblocking_exclusive(path):
                pytest.fail("the original lock was released")
    with jj_folders._try_exclusive(path) as held:
        assert held is True
        with pytest.raises(BlockingIOError):
            with _nonblocking_exclusive(path):
                pytest.fail("the acquired lock did not exclude another holder")
    with _nonblocking_exclusive(path):
        pass
    with pytest.raises(RuntimeError, match="leave locked context"):
        with jj_folders._try_exclusive(path) as held:
            assert held is True
            raise RuntimeError("leave locked context")
    with _nonblocking_exclusive(path):
        pass


def test_move_zones_joins_real_jj_unsaved_workspace_and_zit_lock_deferral(zone_only):
    box, zone = zone_only
    (zone / "zone/src/widget.py").write_text("VALUE = 'zone history'\n")
    old_zone = _record(box, zone, "zone-test", "zone history")
    box.jj("new", "zone-test", cwd=zone)
    (zone / "zone/src/wip.py").write_text("WIP = 'keep unsaved edit'\n")
    working = box.commit_id(cwd=zone)
    published = _advance_local_base(box)

    with jj_folders.zit_lock(box.repo, "zone-test"):
        moves = jj_folders.move_zones(
            box.repo, "main", {"zone-test": zone}, config=box.config,
        )
        assert moves["zone-test"].status == "later"
        assert moves["zone-test"].error is None
        assert moves["zone-test"].conflicts == {}
        assert box.commit_id("zone-test", cwd=zone) == old_zone
        assert box.commit_id(cwd=zone) == working
        assert (zone / "zone/src/wip.py").read_text() == "WIP = 'keep unsaved edit'\n"

    moved = jj_folders.move_zones(
        box.repo, "main", {"zone-test": zone}, config=box.config,
    )["zone-test"]
    assert moved.status == "moved"
    assert moved.error is None
    assert moved.conflicts == {}
    assert moved.squash is None
    assert moved.squash_commit is None
    assert box.commit_id("zone-test-", cwd=zone) == published
    assert box.commit_id("zone-test", cwd=zone) != old_zone
    assert box.commit_id("@-", cwd=zone) == box.commit_id("zone-test", cwd=zone)
    assert (zone / "zone/src/widget.py").read_text() == "VALUE = 'zone history'\n"
    assert (zone / "zone/src/wip.py").read_text() == "WIP = 'keep unsaved edit'\n"
    assert box.jj("file", "show", "-r", "@", "other/hidden.txt", cwd=zone) == "published work"


def test_move_zones_joins_real_jj_request_detection_without_moving_active_request(zone_only):
    box, zone = zone_only
    (zone / "zone/deps/helper.py").write_text("HELPER = 'work beneath active request'\n")
    _record(box, zone, "zone-test", "zone work beneath request")
    request = box.root / "active-request"
    jj_folders.add_request_folder(
        box.repo, zone, request, "active-request", "zone-test", ["zone"], config=box.config,
    )
    (request / "zone/src/requested.py").write_text("REQUESTED = 'active request'\n")
    request_tip = _record(box, request, "request-tip", "active request")
    zone_tip = box.commit_id("zone-test", cwd=zone)
    zone_working = box.commit_id(cwd=zone)
    request_parent = box.commit_id("@-", cwd=request)
    _advance_local_base(box)

    moved = jj_folders.move_zones(
        box.repo, "main", {"zone-test": zone}, config=box.config,
    )["zone-test"]
    assert moved.status == "requests"
    assert moved.error is None
    assert moved.conflicts == {}
    assert box.commit_id("zone-test", cwd=zone) == zone_tip
    assert box.commit_id(cwd=zone) == zone_working
    assert box.commit_id(cwd=request) == request_tip
    assert box.commit_id("@-", cwd=request) == request_parent
    assert (request / "zone/src/requested.py").read_text() == "REQUESTED = 'active request'\n"
    assert (request / "zone/src/widget.py").read_text() == "VALUE = 'seed'\n"


@pytest.mark.parametrize("scenario", ["union", "non-union", "union-deletion"])
def test_move_zones_joins_real_jj_rebase_git_attributes_and_remaining_conflicts(zone_only, scenario):
    box, zone = zone_only
    path = "zone/src/widget.py" if scenario == "non-union" else "docs/design.md"
    (box.repo / ".git/info/attributes").write_text("docs/design.md merge=union\n")
    if scenario == "union-deletion":
        (zone / path).unlink()
    else:
        (zone / path).write_text("zone side\n" if scenario == "non-union" else "unrelated design\nzone decision\n")
    _record(box, zone, "zone-test", "zone change before publish")
    squash = jj_folders.squash(
        box.repo, zone, "main", "zone-test", "outstanding squash", config=box.config,
    )
    (zone / "zone/src/wip.py").write_text("WIP = 'survive conflict resolution'\n")
    published = _advance_local_base(
        box, path, "published side\n" if scenario == "non-union" else "unrelated design\npublished decision\n",
    )

    moved = jj_folders.move_zones(
        box.repo, "main", {"zone-test": zone}, config=box.config,
        approved={"zone-test": squash.commit_id},
    )["zone-test"]
    assert moved.status == "moved"
    assert moved.error is None
    current_squash = box.commit_id(squash.change_id, cwd=zone)
    assert current_squash != squash.commit_id
    assert moved.squash_commit == current_squash
    assert box.commit_id("zone-test", cwd=zone) == current_squash
    assert box.commit_id("zone-test-", cwd=zone) == published
    assert (zone / "zone/src/wip.py").read_text() == "WIP = 'survive conflict resolution'\n"
    if scenario == "union":
        assert moved.conflicts == {}
        assert moved.squash == "changed"
        assert (zone / path).read_text() == "unrelated design\npublished decision\nzone decision\n"
        assert box.jj("log", "--no-graph", "-r", squash.change_id, "-T", "conflict", cwd=zone) == "false"
        assert box.jj("log", "--no-graph", "-r", "@", "-T", "conflict", cwd=zone) == "false"
    else:
        assert moved.squash == "conflicted"
        assert moved.conflicts == {
            current_squash: (path,), box.commit_id(cwd=zone): (path,),
        }
        assert box.jj("log", "--no-graph", "-r", squash.change_id, "-T", "conflict", cwd=zone) == "true"
        listing = box.jj("resolve", "--list", "-r", squash.change_id, cwd=zone)
        assert path in listing
        if scenario == "union-deletion":
            assert "including 1 deletion" in listing
        else:
            materialized = (zone / path).read_text()
            assert "zone side" in materialized
            assert "published side" in materialized


@pytest.mark.parametrize("retirement", ["published", "abandoned"])
def test_squash_out_joins_real_squash_record_with_jj_publication_or_abandonment(zone_only, retirement):
    box, zone = zone_only
    key = "zone/app"
    box.jj("bookmark", "create", key, "-r", "zone-test", cwd=zone)
    state = box.repo / ".jj/codeteam-squash-zone%2Fapp"
    assert not state.exists()
    assert jj_folders.squash_out(box.repo, zone, "main", key, config=box.config) is None
    assert not state.exists()
    state.write_text("")
    assert jj_folders.squash_out(box.repo, zone, "main", key, config=box.config) is None
    assert state.read_bytes() == b""

    (zone / "zone/src/widget.py").write_text("VALUE = 'public squash query'\n")
    _record(box, zone, key, "zone work to query")
    # The caller holds the real lock across check and act, as the interface requires.
    with jj_folders.zit_lock(box.repo, key):
        assert jj_folders.squash_out(box.repo, zone, "main", key, config=box.config) is None
        made = jj_folders.squash(
            box.repo, zone, "main", key, "queryable squash", config=box.config,
            lock=lambda path: nullcontext(),
        )
        assert jj_folders.squash_out(box.repo, zone, "main", key, config=box.config) == made.change_id
    assert made.conflicted is False
    assert box.git("show", f"{made.commit_id}:zone/src/widget.py") == "VALUE = 'public squash query'"
    assert box.git("rev-parse", key) == made.commit_id
    recorded = state.read_bytes()
    assert recorded == (made.change_id + "\n").encode()

    if retirement == "published":
        # Being an ancestor of origin counts too, not just equality with origin.
        box.jj("new", made.change_id)
        (box.repo / "other/hidden.txt").write_text("later published work\n")
        published = _record(box, box.repo, "main", "main includes squash and later work")
        assert published != made.commit_id
        box.git("merge-base", "--is-ancestor", made.commit_id, "main")
        assert box.git("show", "main:zone/src/widget.py") == "VALUE = 'public squash query'"
    else:
        box.jj("abandon", made.change_id, cwd=zone)
        assert box.jj("log", "--no-graph", "-r", f"present({made.change_id})", "-T", "change_id", cwd=zone) == ""
        assert box.git("rev-parse", "main") == box.seed

    origin = box.git("rev-parse", "main")
    # jj deletes a bookmark on an abandoned change; absence is part of this snapshot.
    zone_tip = box.commit_id(f"present({key})", cwd=zone)
    working = box.commit_id(cwd=zone)
    assert jj_folders.squash_out(box.repo, zone, "main", key, config=box.config) is None
    # A query interprets the retained record; it does not prune it or move history.
    assert state.read_bytes() == recorded
    assert box.git("rev-parse", "main") == origin
    assert box.commit_id(f"present({key})", cwd=zone) == zone_tip
    assert box.commit_id(cwd=zone) == working


def test_resolve_revision_joins_real_jj_cardinality_with_git_commit_identity(zone_only):
    box, zone = zone_only
    (zone / "zone/src/widget.py").write_text("VALUE = 'revision outcome'\n")
    _record(box, zone, "zone-test", "single revision to resolve")
    commit = box.git("rev-parse", "zone-test")
    # jj show and Git supply independent identities, not the resolver's log template.
    shown = box.jj("show", "--no-patch", "-r", "zone-test", cwd=zone)
    change = next(line.removeprefix("Change ID: ") for line in shown.splitlines() if line.startswith("Change ID: "))
    assert len(change) == 32 and len(commit) == 40
    assert box.git("show", f"{commit}:zone/src/widget.py") == "VALUE = 'revision outcome'"
    working = box.commit_id(cwd=zone)
    assert jj_folders.resolve_revision(zone, "zone-test", config=box.config) == (change, commit)

    with pytest.raises(jj_folders.JjError) as empty:
        jj_folders.resolve_revision(zone, "none()", config=box.config)
    assert str(empty.value) == "cannot resolve none() to one change: ''"
    with pytest.raises(jj_folders.JjError) as several:
        jj_folders.resolve_revision(zone, "main | zone-test", config=box.config)
    assert str(several.value).startswith("cannot resolve main | zone-test to one change: ")
    assert commit in str(several.value) and box.seed in str(several.value)
    assert box.commit_id(cwd=zone) == working
    assert box.git("rev-parse", "zone-test") == commit
    assert box.git("rev-parse", "main") == box.seed


def test_put_folder_on_joins_real_jj_new_parent_and_materialized_sparse_workspace(zone_and_request):
    box, zone, request = zone_and_request
    before = box.commit_id(cwd=zone)
    request_before = box.commit_id(cwd=request)
    box.jj("new", "main")
    (box.repo / "zone/src/widget.py").write_text("VALUE = 'new folder target'\n")
    target = _record(box, box.repo, "zone-test", "newest zone content")
    repo_before = box.commit_id()
    assert (zone / "zone/src/widget.py").read_text() == "VALUE = 'seed'\n"

    assert jj_folders.put_folder_on(zone, "zone-test", config=box.config) is None
    assert box.commit_id(cwd=zone) not in (before, target)
    assert box.commit_id("@-", cwd=zone) == target
    assert box.jj("diff", "--from", "@-", "--to", "@", "--summary", cwd=zone) == ""
    assert (zone / "zone/src/widget.py").read_text() == "VALUE = 'new folder target'\n"
    assert not (zone / "other").exists()
    assert box.git("rev-parse", "zone-test") == target
    assert box.git("rev-parse", "main") == box.seed
    assert box.commit_id() == repo_before
    assert box.commit_id(cwd=request) == request_before
    assert (request / "zone/src/widget.py").read_text() == "VALUE = 'seed'\n"


@pytest.mark.parametrize(
    ("repo_location", "raises"),
    [("outside-repo", False), ("sandbox-repo", True)],
    ids=["outside-repo", "sandbox-repo"],
)
def test_user_config_kept(tmp_path, repo_location, raises):
    user_config = tmp_path / "config-home" / "jj"
    user_config.mkdir(parents=True)
    (user_config / "config.toml").write_text("")
    jj_config = tmp_path / "jj.toml"
    jj_config.write_text('[user]\nname = "Test"\nemail = "test@example.invalid"\n')
    sandbox_root = (tmp_path / "sandbox").resolve()
    sandbox_root.mkdir()
    repo = sandbox_root / "repo" if repo_location == "sandbox-repo" else tmp_path / "other-repo"
    env = {key: value for key, value in os.environ.items() if not key.startswith(("JJ_", "GIT_"))}
    env.update(XDG_CONFIG_HOME=str(user_config.parent), JJ_CONFIG=str(jj_config))
    completed = False

    with pytest.raises(AssertionError) if raises else nullcontext():
        with _user_config_kept(user_config, sandbox_root):
            for args in ([JJ, "git", "init", str(repo)],
                         [JJ, "--repository", str(repo), "config", "set", "--repo", "user.name", "Test"]):
                result = subprocess.run(
                    args, cwd=tmp_path, env=env, capture_output=True, text=True,
                    stdin=subprocess.DEVNULL, timeout=RUN_BOUND,
                )
                assert result.returncode == 0, (args, result.stdout, result.stderr)
            metadata = list((user_config / "repos").glob("*/metadata.binpb"))
            assert len(metadata) == 1
            assert os.fsencode(repo.resolve()) in metadata[0].read_bytes()
            completed = True
    assert completed
