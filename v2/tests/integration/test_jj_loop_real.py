"""Patrol and backup selection joined to real wo-cut, jj commits, join and Git.

Only disposable teams under the team sandbox are used. No loop, session, backup
push, queue daemon or live team runs; Runtime is used only to select branches.
"""

import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from codeteam2.own_since import own_since  # noqa: E402
from codeteam2.own_work_time import own_work_time  # noqa: E402
from codeteam2.patrol import stalled_work_orders  # noqa: E402
from codeteam2.scheduler import Runtime  # noqa: E402
from codeteam2.team import Team  # noqa: E402


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

LAND = Path(__file__).resolve().parents[3] / "bin" / "codeteam-land"
TEAM_ROOT = Path.home() / "devlop" / "team-codeteam-jj"
JJ = "/opt/homebrew/bin/jj"


def config_state(root):
    """Observe the actual user config without following symlinks or counting atime."""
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


class LoopSandbox:
    def __init__(self, root):
        self.repo = root / "repo"
        self.team = root / "team"
        self.land_dir = self.team / "land"
        self.config = self.land_dir / "jj-config.toml"
        self.manifest = root / "fixture.toml"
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
        )
        # Direct inspections and library children use the same S-6 config home.
        # Git retains its separately isolated config, not a relocated XDG config.
        self.jj_env = {
            **self.env,
            "XDG_CONFIG_HOME": str(self.config.parent / "jj-config-home"),
        }
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        hooks = root / "empty-hooks"
        hooks.mkdir()
        self.git("config", "core.hooksPath", str(hooks))
        self.git("config", "commit.gpgSign", "false")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@local")
        (self.repo / "app").mkdir()
        (self.repo / "app/work.txt").write_text("seed\n")
        self.git("add", ".")
        self.git("commit", "-qm", "seed")
        self.seed = self.git("rev-parse", "HEAD").stdout.strip()
        self.git("branch", "integration")
        self.git("branch", "landing")
        remote = root / "remote.git"
        self.run(["git", "init", "--bare", "-q", remote])
        self.git("remote", "add", "origin", str(remote))
        self.git("push", "-qu", "origin", "main")
        self.manifest.write_text(f'''product = "jj-loop-fixture"
repo = {json.dumps(str(self.repo))}
base = "main"
integration = "integration"
worktree_root = {json.dumps(str(self.team))}
[[lanes]]
name = "app"
path = "app"
owns = ["app"]
[land]
v55 = true
seed_index = false
interface = false
notify = "true"
bob_notify = "true"
''')

    def run(self, args, *, cwd=None, env=None):
        result = subprocess.run(
            [str(arg) for arg in args], cwd=cwd or self.repo,
            env=self.env if env is None else env, capture_output=True,
            text=True, stdin=subprocess.DEVNULL,
        )
        assert result.returncode == 0, f"{args}\n{result.stdout}{result.stderr}"
        return result

    def git(self, *args, cwd=None):
        return self.run(["git", *args], cwd=cwd)

    def jj(self, *args, cwd):
        return self.run([
            JJ, "--no-pager", "--color", "never",
            "--config", 'ui.editor="false"', *args,
        ], cwd=cwd, env=self.jj_env)

    def land(self, *args):
        return self.run([LAND, self.manifest, *args])

    def cut(self):
        tree = self.team / "wo/app/loop-work"
        assert self.land("wo-cut", "app", "loop-work").stdout == f"{tree}\n"
        return tree

    def record(self):
        return json.loads((self.land_dir / "wo/loop-work.json").read_text())


@pytest.fixture
def sandbox(monkeypatch):
    user_config = Path.home() / ".config/jj"
    before = config_state(user_config)
    try:
        with tempfile.TemporaryDirectory(
            dir=TEAM_ROOT / "sandbox", prefix="jj-loop-real-",
        ) as folder:
            box = LoopSandbox(Path(folder).resolve())
            # Patrol and backup use their real Git subprocesses in this process.
            # Isolate those config reads too; no jj or HOME override is needed.
            for key in tuple(os.environ):
                if key.startswith("GIT_"):
                    monkeypatch.delenv(key)
            for key, value in box.env.items():
                if key.startswith("GIT_"):
                    monkeypatch.setenv(key, value)
            yield box
    finally:
        assert config_state(user_config) == before, "real command changed ~/.config/jj (R-27)"


def test_patrol_joins_real_request_commit_and_join_to_git_own_work(sandbox):
    box = sandbox
    tree = box.cut()
    rec = box.record()
    assert rec["v55"] is True
    assert rec["bookmark"] == "zone/app"

    def request_git(*args):
        return box.git(*args, cwd=tree).stdout

    assert own_since(rec, "app") == "zone/app"
    assert own_work_time(tree, own_since(rec, "app")) is None
    (tree / "app/work.txt").write_text("request outcome\n")
    box.jj("commit", "-m", "request outcome", cwd=tree)
    head = request_git("rev-parse", "HEAD").strip()
    empty_child = box.jj("log", "--no-graph", "-r", "@", "-T", "commit_id", cwd=tree).stdout.strip()
    committed = box.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id", cwd=tree).stdout.strip()
    assert head == committed
    assert head != empty_child
    assert request_git("show", "HEAD:app/work.txt") == "request outcome\n"
    assert request_git("rev-list", "--count", "zone/app..HEAD").strip() == "1"
    assert own_work_time(tree, own_since(rec, "app")) == float(request_git("log", "-1", "--format=%ct").strip())

    # A literal two-hour age tests the stalled outcome, not elapsed runtime.
    now = int(request_git("log", "-1", "--format=%ct").strip()) + 7200
    flags = stalled_work_orders(box.land_dir, {"app": "absent"}, {}, {}, now)
    assert len(flags) == 1
    assert flags[0].startswith("app: STALLED WORK ORDER loop-work,")

    assert box.land("join", "loop-work").stdout == "joined loop-work: zone/app\n"
    assert not tree.exists()
    assert not (box.land_dir / "wo/loop-work.json").exists()
    retired = json.loads((box.land_dir / "wo/loop-work.retired.json").read_text())
    assert retired["removed_by"] == "join"
    assert retired["joined"]
    assert box.git("rev-parse", "zone/app").stdout.strip() == head
    assert box.git("show", "zone/app:app/work.txt").stdout == "request outcome\n"
    assert box.git("rev-parse", "integration").stdout.strip() == box.seed
    assert stalled_work_orders(box.land_dir, {"app": "absent"}, {}, {}, now) == []


def test_backup_selection_joins_v55_manifest_to_real_detached_zone_bookmark(sandbox):
    box = sandbox
    tree = box.cut()
    assert box.git("branch", "--show-current", cwd=tree).stdout == ""
    assert "branch refs/heads/zone/app\n" not in box.git("worktree", "list", "--porcelain").stdout
    assert box.git("rev-parse", "refs/heads/zone/app").stdout.strip() == box.seed

    # Only the real manifest parser and read-only branch selector are needed;
    # constructing a running Runtime would introduce unrelated loop services.
    runtime = object.__new__(Runtime)
    runtime.team = Team(box.manifest)
    assert runtime.team.t.m["land"]["v55"] is True
    assert sorted(runtime.backup_branches()) == ["integration", "zone/app"]
