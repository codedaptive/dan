"""codeteam-land commands joined to real jj, Git, sparse workspaces and records.

All teams, repositories and workspaces are disposable children of the team sandbox.
The sandbox environment contains direct and CLI-child jj config writes (S-6).
Git uses an explicit empty global config with system config disabled; no gh runs.
Guard cases start at the reviewed Stage 4 input boundary; they do not test Stage 2
or manufacture test receipts, run queue daemons, or promote anything.
"""

import json
import os
from pathlib import Path
import shlex
import stat
import subprocess
import tempfile
import tomllib

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

LAND = Path(__file__).resolve().parents[2] / "bin" / "codeteam-land"
TEAM_ROOT = Path.home() / "devlop" / "team-codeteam-jj"
JJ = "/opt/homebrew/bin/jj"


def config_state(root):
    """Snapshot the real user config, including symlinks, without following them."""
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


class TeamSandbox:
    def __init__(self, root):
        self.root = root
        self.repo = root / "repo"
        self.team = root / "team"
        self.land_dir = self.team / "land"
        self.manifest = root / "fixture.toml"
        self.config = self.land_dir / "jj-config.toml"
        self.env = {
            key: value for key, value in os.environ.items()
            if not key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_"))
        }
        global_config = root / "git-global"
        global_config.write_text("")
        self.env.update(
            GIT_CONFIG_GLOBAL=str(global_config), GIT_CONFIG_NOSYSTEM="1",
            GIT_TERMINAL_PROMPT="0", LC_ALL="C", JJ_CONFIG=str(self.config),
            GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@local",
            GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@local",
            # CLI-child jj inherits this too; Git's config is isolated above.
            XDG_CONFIG_HOME=str(self.config.parent / "jj-config-home"),
        )
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        hooks = root / "empty-hooks"
        hooks.mkdir()
        self.git("config", "core.hooksPath", str(hooks))
        self.git("config", "commit.gpgSign", "false")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@local")
        for name, contents in {
            "app/a.txt": "app seed\n", "app/b.txt": "second app file\n",
            "lib/l.txt": "dependency\n", "other/hidden.txt": "excluded\n",
            "README.md": "root build input\n",
        }.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(contents)
        self.git("add", ".")
        self.git("commit", "-qm", "seed")
        self.seed = self.git("rev-parse", "HEAD").stdout.strip()
        self.git("branch", "integration")
        self.git("branch", "landing")
        remote = root / "remote.git"
        self.run(["git", "init", "--bare", "-q", str(remote)])
        self.git("remote", "add", "origin", str(remote))
        self.git("push", "-qu", "origin", "main")
        self.configure(v55=True)

    def run(self, argv, *, cwd=None, expected=0):
        result = subprocess.run(
            [str(arg) for arg in argv], cwd=cwd or self.repo, env=self.env,
            capture_output=True, text=True, stdin=subprocess.DEVNULL,
        )
        assert result.returncode == expected, (
            f"{argv}: expected {expected}, got {result.returncode}\n"
            f"{result.stdout}{result.stderr}"
        )
        return result

    def git(self, *args, cwd=None):
        return self.run(["git", *args], cwd=cwd)

    def jj(self, *args, cwd=None):
        return self.run([
            JJ, "--no-pager", "--color", "never", "--config", 'ui.editor="false"', *args,
        ], cwd=cwd)

    def land(self, *args, expected=0):
        return self.run([LAND, self.manifest, *args], expected=expected)

    def configure(self, *, v55):
        self.manifest.write_text(f'''repo = {json.dumps(str(self.repo))}
base = "main"
integration = "integration"
worktree_root = {json.dumps(str(self.team))}
[[lanes]]
name = "app"
path = "app"
owns = ["app"]
deps = ["lib"]
[[lanes]]
name = "lib"
path = "lib"
[land]
v55 = {str(v55).lower()}
root_files = ["README.md"]
seed_index = false
interface = false
notify = "true"
bob_notify = "true"
''')

    def cut(self, wo, *args):
        result = self.land("wo-cut", "app", wo, *args)
        path = self.team / "wo" / "app" / wo
        assert result.stdout == f"{path}\n"
        return path

    def record(self, wo, suffix="json"):
        return json.loads((self.land_dir / "wo" / f"{wo}.{suffix}").read_text())

    def git_worktrees(self):
        return {
            Path(line.removeprefix("worktree ")).resolve()
            for line in self.git("worktree", "list", "--porcelain").stdout.splitlines()
            if line.startswith("worktree ")
        }

    def commit_id(self, revision, *, cwd=None):
        return self.jj("log", "--no-graph", "-r", revision, "-T", "commit_id", cwd=cwd).stdout.strip()


@pytest.fixture
def sandbox():
    user_config = Path.home() / ".config" / "jj"
    before = config_state(user_config)
    try:
        with tempfile.TemporaryDirectory(
            dir=TEAM_ROOT / "sandbox", prefix="land-v55-real-",
        ) as folder:
            yield TeamSandbox(Path(folder).resolve())
    finally:
        assert config_state(user_config) == before, "real command changed ~/.config/jj (R-27)"


def test_wo_cut_and_folder_remove_join_cli_jj_sparse_files_and_records(sandbox):
    box = sandbox
    tree = box.cut("sparse")
    zone = box.team / "zwt" / "app"
    for folder in (zone, tree):
        assert (folder / "app/a.txt").read_text() == "app seed\n"
        assert (folder / "lib/l.txt").read_text() == "dependency\n"
        assert (folder / "README.md").read_text() == "root build input\n"
        assert not (folder / "other").exists()
    # Real colocated jj workspaces have Git worktree registrations too, but
    # unlike legacy wo-cut they have jj workspace names and no wo/* branch.
    assert tree in box.git_worktrees()
    assert zone in box.git_worktrees()
    assert box.git("branch", "--list", "wo/app/sparse").stdout == ""
    assert not (tree / ".codegraph").exists()
    rec = box.record("sparse")
    assert rec["workspace"] == "rwt-sparse"
    assert rec["zone_folder"] == str(zone)
    assert rec["bookmark"] == "zone/app"
    assert rec["paths"] == ["app", "lib", "README.md"]
    assert rec["base"] == box.seed
    assert "branch" not in rec
    assert box.commit_id("@-", cwd=tree) == box.seed
    config = tomllib.loads(box.config.read_text())
    assert config["user"] == {"name": "Fixture", "email": "fixture@local"}
    assert box.jj("config", "get", "user.email", cwd=tree).stdout.strip() == "fixture@local"
    assert box.config.is_relative_to(box.team)
    assert "rwt-sparse:" in box.jj("workspace", "list").stdout

    box.land("folder-remove", "sparse")
    assert not tree.exists()
    assert tree not in box.git_worktrees()
    assert zone.is_dir()
    assert "rwt-sparse:" not in box.jj("workspace", "list").stdout
    assert "zwt-app:" in box.jj("workspace", "list").stdout
    assert not (box.land_dir / "wo/sparse.json").exists()
    retired = box.record("sparse", "retired.json")
    assert retired["removed_by"] == "folder-remove"
    assert retired["retired"]


def test_narrow_request_joins_cli_to_newest_zone_bookmark_not_integration(sandbox):
    box = sandbox
    box.cut("initial")
    box.land("folder-remove", "initial")
    zone = box.team / "zwt" / "app"
    (zone / "app/a.txt").write_text("newest zone work\n")
    box.jj("describe", "-m", "zone work", cwd=zone)
    box.jj("bookmark", "set", "zone/app", "-r", "@", cwd=zone)
    newest = box.commit_id("zone/app", cwd=zone)
    assert newest != box.seed

    tree = box.cut("narrow", "--paths", "app/a.txt", "README.md")
    assert (tree / "app/a.txt").read_text() == "newest zone work\n"
    assert (tree / "README.md").read_text() == "root build input\n"
    assert not (tree / "app/b.txt").exists()
    assert not (tree / "lib").exists()
    assert not (tree / "other").exists()
    assert box.commit_id("@-", cwd=tree) == newest
    assert box.record("narrow")["base"] == newest
    assert box.record("narrow")["paths"] == ["app/a.txt", "README.md"]
    assert box.git("rev-parse", "integration").stdout.strip() == box.seed
    box.land("folder-remove", "narrow")
    assert not tree.exists()


@pytest.mark.parametrize("ref", ["integration", "main"])
def test_position_guard_joins_external_jj_move_acceptance_and_real_git_landing(sandbox, ref):
    box = sandbox
    # Initialize real jj through the public folder command. Legacy reviewed Git
    # orders remain the supported Stage 4 input while v55 folders cannot land yet.
    box.cut("bootstrap")
    box.land("folder-remove", "bootstrap")
    tree = box.team / "wo" / "app" / "reviewed"
    box.git("worktree", "add", "-qb", "wo/app/reviewed", str(tree), "integration")
    (tree / "app/a.txt").write_text("reviewed outcome\n")
    box.git("add", "app/a.txt", cwd=tree)
    box.git("commit", "-qm", "reviewed work", cwd=tree)
    tip = box.git("rev-parse", "HEAD", cwd=tree).stdout.strip()
    (box.land_dir / "wo/reviewed.json").write_text(json.dumps({
        "wo": "reviewed", "zone": "app", "tree": str(tree),
        "branch": "wo/app/reviewed", "base": box.seed,
    }))
    queue = box.land_dir / "queue" / "001-reviewed.json"
    queue.write_text(json.dumps({
        "wo": "reviewed", "wos": ["reviewed"], "tip": tip,
        "base": box.seed, "zones": ["app"], "review": "land",
    }))
    box.land("accept-positions")
    positions = box.land_dir / "v55-positions.json"
    recorded = positions.read_bytes()
    # This command deliberately does not use the script's CODETEAM_LAND_TOOL
    # marker; real jj moves the guarded Git ref without running a Git hook.
    moved = box.git(
        "commit-tree", f"{box.seed}^{{tree}}", "-p", box.seed, "-m", "outside move",
    ).stdout.strip()
    # jj imports reachable Git commits, not an unreferenced commit-tree object.
    box.git("update-ref", "refs/heads/outside", moved)
    box.jj("bookmark", "set", ref, "-r", moved)
    assert box.git("rev-parse", ref).stdout.strip() == moved
    queued = queue.read_bytes()
    result = box.land("land-one", "reviewed", expected=5)
    assert "v55 guard" in result.stderr
    assert "integration or base is off its recorded position" in result.stderr
    assert box.git("rev-parse", "landing").stdout.strip() == box.seed
    assert box.git("show", "landing:app/a.txt").stdout == "app seed\n"
    assert queue.read_bytes() == queued
    assert positions.read_bytes() == recorded
    stopped = box.land_dir / "v55-stopped.json"
    stop = json.loads(stopped.read_text())
    assert stop["current"][f"refs/heads/{ref}"] == moved
    assert stop["recorded"][f"refs/heads/{ref}"] == box.seed

    box.land("accept-positions")
    expected_refs = {"refs/heads/integration": box.seed, "refs/heads/main": box.seed}
    expected_refs[f"refs/heads/{ref}"] = moved
    assert json.loads(positions.read_text())["refs"] == expected_refs
    assert not stopped.exists()
    box.land("land-one", "reviewed")
    assert box.git("show", "landing:app/a.txt").stdout == "reviewed outcome\n"
    assert box.git("rev-parse", "refs/landed/reviewed").stdout.strip() == tip
    assert not queue.exists()
    assert not tree.exists()
    assert box.record("reviewed", "landed.json")["landed_commit"] == box.git("rev-parse", "landing").stdout.strip()
    assert json.loads(positions.read_text())["refs"] == expected_refs


def test_switch_off_joins_legacy_wo_cut_to_git_worktree_without_jj(sandbox):
    box = sandbox
    box.configure(v55=False)
    tree = box.cut("legacy")
    assert tree in box.git_worktrees()
    assert box.git("branch", "--show-current", cwd=tree).stdout.strip() == "wo/app/legacy"
    assert box.git("rev-parse", "HEAD", cwd=tree).stdout.strip() == box.seed
    assert (tree / "other/hidden.txt").read_text() == "excluded\n"
    rec = box.record("legacy")
    assert rec["branch"] == "wo/app/legacy"
    assert "workspace" not in rec
    assert not (box.repo / ".jj").exists()
    assert not (box.team / "zwt").exists()
    assert not box.config.exists()


def commit_request(box, name, path, contents):
    tree = box.cut(name)
    (tree / path).write_text(contents)
    box.jj("commit", "-m", name, cwd=tree)
    return tree


def initial_squash(box):
    commit_request(box, "feature", "app/a.txt", "reviewed feature\n")
    box.land("join", "feature")
    result = box.land("squash", "app", "-m", "reviewed app feature")
    verb, change, commit = result.stdout.split()
    assert verb == "squash"
    assert box.commit_id(change) == commit
    assert box.commit_id("zone/app") == commit
    assert box.jj("file", "show", "-r", change, "app/a.txt").stdout == "reviewed feature\n"
    assert box.commit_id(f"{change}-") == box.seed
    return change, commit


def test_join_cli_rebases_real_request_before_join_and_refuses_unsaved_work(sandbox):
    box = sandbox
    first = commit_request(box, "first", "app/a.txt", "first request\n")
    second = commit_request(box, "second", "app/b.txt", "second request\n")
    (second / "app/unsaved.txt").write_text("not committed\n")
    original = box.commit_id("zone/app")
    refused = box.land("join", "second", expected=5)
    assert "uncommitted changes" in refused.stderr
    assert "app/unsaved.txt" in refused.stderr
    assert box.commit_id("zone/app") == original == box.seed
    assert "joined" not in box.record("second")
    assert (second / "app/unsaved.txt").read_text() == "not committed\n"
    box.jj("commit", "-m", "save remaining work", cwd=second)

    box.land("join", "first")
    first_tip = box.commit_id("@-", cwd=first)
    assert box.commit_id("zone/app") == first_tip
    moved = box.land("join", "second", expected=3)
    assert moved.stdout == "moved second: rebased onto zone/app; run the request's tests again, then join again\n"
    assert box.commit_id("zone/app") == first_tip
    assert "joined" not in box.record("second")
    # The rebased request contains both units' outcomes before the second join.
    assert (second / "app/a.txt").read_text() == "first request\n"
    assert (second / "app/b.txt").read_text() == "second request\n"
    assert box.jj("log", "--no-graph", "-r", f"{first_tip} & ::@-", "-T", "commit_id", cwd=second).stdout == first_tip
    joined = box.land("join", "second")
    assert joined.stdout == "joined second: zone/app\n"
    assert box.record("second")["joined"]
    assert box.commit_id("zone/app") == box.commit_id("@-", cwd=second)
    assert box.jj("file", "show", "-r", "zone/app", "app/unsaved.txt").stdout == "not committed\n"
    assert box.git("rev-parse", "integration").stdout.strip() == box.seed


def test_zit_cli_holds_real_flock_through_steps_and_retires_only_safe_joined_folders(sandbox):
    box = sandbox
    joined = commit_request(box, "joined", "app/a.txt", "zone outcome\n")
    box.land("join", "joined")
    dirty = commit_request(box, "dirty", "app/b.txt", "joined but retained\n")
    box.land("join", "dirty")
    (dirty / "app/unsaved.txt").write_text("keep this work\n")
    waiting = box.cut("not-joined")
    lock = box.repo / ".jj/codeteam-zit-zone%2Fapp.lock"
    receipt = box.root / "zit-receipt.json"
    fail = box.root / "fail-zit"
    probe = box.root / "zit-probe.py"
    # A real child step probes flock while cmd_zit is executing it. No clock or
    # scheduler ordering is involved; failure and success use the same real lock.
    probe.write_text('''import fcntl, json, os, pathlib, sys
lock, receipt, fail, zone = map(pathlib.Path, sys.argv[1:])
with lock.open("a+") as handle:
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        held = True
    else:
        held = False
assert held, "zit did not hold its zone lock during its test step"
assert pathlib.Path.cwd() == zone
assert os.environ["CODETEAM_TEST_GROUP"] == "integration"
assert (zone / "app/a.txt").read_text() == "zone outcome\\n"
assert (zone / "app/b.txt").read_text() == "joined but retained\\n"
receipt.write_text(json.dumps({"locked": held, "group": os.environ["CODETEAM_TEST_GROUP"], "cwd": str(zone)}))
sys.exit(7 if fail.exists() else 0)
''')
    zone = box.team / "zwt/app"
    command = shlex.join(["python3", str(probe), str(lock), str(receipt), str(fail), str(zone)])
    with box.manifest.open("a") as manifest:
        manifest.write(f"test = {json.dumps(command)}\n")
    fail.write_text("exercise the failing ZIT outcome\n")
    failed = box.land("zit", "app", expected=3)
    assert "zit app: FAIL" in failed.stdout
    assert json.loads(receipt.read_text()) == {"locked": True, "group": "integration", "cwd": str(zone)}
    assert joined.is_dir() and dirty.is_dir() and waiting.is_dir()
    assert box.record("joined")["joined"]
    assert not (box.land_dir / "wo/joined.retired.json").exists()

    fail.unlink()
    passed = box.land("zit", "app")
    assert "zit app: PASS" in passed.stdout
    assert "kept dirty: uncommitted changes" in passed.stdout
    assert not joined.exists()
    assert joined not in box.git_worktrees()
    assert "rwt-joined:" not in box.jj("workspace", "list").stdout
    assert not (box.land_dir / "wo/joined.json").exists()
    assert box.record("joined", "retired.json")["removed_by"] == "zit"
    assert dirty.is_dir() and waiting.is_dir()
    assert (dirty / "app/unsaved.txt").read_text() == "keep this work\n"
    assert "joined" not in box.record("not-joined")
    # Lock lifetime ends with the command, including on its earlier failure.
    import fcntl
    with lock.open("a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(handle, fcntl.LOCK_UN)


def test_squash_show_and_approval_cli_join_real_rework_and_content_preserving_rebase(sandbox):
    box = sandbox
    change, approved = initial_squash(box)
    whole = box.land("show", change).stdout
    assert f"Change ID: {change}" in whole
    assert "app/a.txt" in whole and "reviewed feature" in whole
    assert "app/b.txt" not in whole
    box.land("approve", change, approved)
    approval = box.land_dir / "approvals" / f"{change}.json"
    record = json.loads(approval.read_text())
    assert record["change_id"] == change
    assert record["commit_id"] == approved
    assert record["how"] == "review" and record["previous"] is None
    assert record["approved"]
    assert box.land("show", change, "--since-approval").stdout == ""
    unchanged = approval.read_bytes()
    assert "(unchanged)" in box.land("approve", change).stdout
    assert approval.read_bytes() == unchanged

    fix = commit_request(box, "fix", "app/b.txt", "finding fixed\n")
    box.land("join", "fix")
    reworked = box.land("squash", "app").stdout.split()
    assert reworked[0:2] == ["rework", change]
    current = box.commit_id(change)
    assert reworked[2] == current and current != approved
    assert box.commit_id("zone/app") == current
    assert box.jj("file", "show", "-r", change, "app/a.txt").stdout == "reviewed feature\n"
    assert box.jj("file", "show", "-r", change, "app/b.txt").stdout == "finding fixed\n"
    delta = box.land("show", change, "--since-approval").stdout
    assert "app/b.txt" in delta and "finding fixed" in delta
    assert "app/a.txt" not in delta and "reviewed feature" not in delta
    refused = box.land("approve", change, expected=3)
    assert "changed since its approval" in refused.stderr
    assert approval.read_bytes() == unchanged
    stale = box.land("approve", change, approved, expected=5)
    assert "review it again" in stale.stderr
    assert approval.read_bytes() == unchanged
    box.land("approve", change, current)
    assert json.loads(approval.read_text())["previous"] == approved

    # Change only the squash's base, not its own diff. S-3 must update the
    # approved commit without another explicit COMMIT and preserve change ID.
    box.jj("new", "main")
    (box.repo / "lib/l.txt").write_text("new upstream dependency\n")
    box.jj("commit", "-m", "upstream dependency")
    box.jj("bookmark", "set", "main", "-r", "@-")
    box.jj("rebase", "-s", change, "-o", "main")
    rebased = box.commit_id(change)
    assert rebased != current
    assert box.jj("file", "show", "-r", change, "lib/l.txt").stdout == "new upstream dependency\n"
    assert box.land("show", change, "--since-approval").stdout == ""
    rerecorded = box.land("approve", change)
    assert rerecorded.stdout == f"re-recorded {change} {rebased} (no change since {current})\n"
    record = json.loads(approval.read_text())
    assert (record["change_id"], record["commit_id"], record["previous"], record["how"]) == (
        change, rebased, current, "re-record",
    )
    assert fix.is_dir()


@pytest.mark.parametrize("conflicted", [False, True], ids=["clean", "conflicted"])
def test_would_merge_cli_joins_real_merge_conflicts_and_cleanup_without_moving_integration(sandbox, conflicted):
    box = sandbox
    change, squash = initial_squash(box)
    if conflicted:
        box.jj("new", box.seed)
        (box.repo / "app/a.txt").write_text("integration competing edit\n")
        box.jj("commit", "-m", "integration side")
        box.jj("bookmark", "set", "integration", "-r", "@-")
    before = box.git("rev-parse", "integration").stdout.strip()
    content = "integration competing edit\n" if conflicted else "app seed\n"
    assert box.git("show", "integration:app/a.txt").stdout == content
    result = box.land("would-merge", change, expected=2 if conflicted else 0)
    expected = f"would-merge {change}: " + ("conflicted\n  app/a.txt\n" if conflicted else "clean\n")
    assert result.stdout == expected
    assert box.git("rev-parse", "integration").stdout.strip() == before
    assert box.git("show", "integration:app/a.txt").stdout == content
    assert box.commit_id(change) == squash
    assert box.commit_id("zone/app") == squash
    assert box.jj("file", "show", "-r", change, "app/a.txt").stdout == "reviewed feature\n"
    assert box.jj("log", "--no-graph", "-r", 'description("would-merge check")', "-T", "commit_id").stdout == ""
