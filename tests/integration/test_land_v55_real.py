"""Real-team sandbox fixtures, and the legacy (v55 off) wo-cut case.

Tests of the land, shared and zonetool zones load the fixtures here by path.
All teams, repositories and worktrees are disposable children of the team sandbox.
The sandbox environment contains direct and in-process-command jj config writes (S-6).
Git uses an explicit empty global config with system config disabled; no gh runs.
A stub tmutil comes first on PATH (stub_tmutil), so team_env never reaches Time Machine (S-33).
"""

import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

import pytest

# Zone and validation tests also load these fixtures with run_path, which does not add their folder.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from jj_user_config_state import jj_user_config_state
from quiet_seed import quiet_seed
from stub_tmutil import stub_tmutil


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[2]
LAND = ROOT / "bin" / "codeteam-land"
JJ = "/opt/homebrew/bin/jj"
SEED = tempfile.TemporaryDirectory(prefix="land-v55-real-seed-", dir=ROOT)
STUB_BIN = stub_tmutil(Path(SEED.name) / "stub-bin")


def environment(root: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_"))}
    global_config = root / "git-global"
    global_config.write_text("")
    config = root / "team" / "land" / "jj-config.toml"
    env.update(
        GIT_CONFIG_GLOBAL=str(global_config), GIT_CONFIG_NOSYSTEM="1",
        GIT_TERMINAL_PROMPT="0", LC_ALL="C", JJ_CONFIG=str(config),
        GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@local",
        GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@local",
        XDG_CONFIG_HOME=str(config.parent / "jj-config-home"),
        CODETEAM_QUEUE_DIR=str(root / "build-queue"),
        PATH=f"{STUB_BIN}:{env.get('PATH', os.defpath)}",
    )
    return env


loader = importlib.machinery.SourceFileLoader("cl_v55_real", str(LAND))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = cl
with patch.dict(os.environ, environment(Path(SEED.name)), clear=True):
    loader.exec_module(cl)


@pytest.fixture(scope="module")
def repository_seed():
    """Copy standalone Git history, before jj, hooks or absolute worktree links exist."""
    # Imported fixtures run once per module; each needs its own repository seed.
    root = Path(tempfile.mkdtemp(dir=SEED.name, prefix="repository-"))
    repo = root / "repo"
    repo.mkdir()
    env = environment(root)

    def git(*args):
        return subprocess.run(["git", *args], cwd=repo, env=env, check=True,
                              capture_output=True, text=True)

    git("init", "-q", "-b", "main")
    quiet_seed(repo)
    git("config", "commit.gpgSign", "false")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@local")
    for name, contents in {
        "app/a.txt": "app seed\n", "app/b.txt": "second app file\n",
        "lib/l.txt": "dependency\n", "other/hidden.txt": "excluded\n",
        "README.md": "root build input\n",
    }.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents)
    git("add", ".")
    git("commit", "-qm", "seed")
    git("branch", "integration")
    git("branch", "landing")
    git("init", "--bare", "-q", str(root / "remote.git"))
    quiet_seed(root / "remote.git", bare=True)
    return root


def config_state(root, *, sandbox_paths=None):
    """Snapshot user config, limiting ownership only when the caller supplies paths.

    One-argument consumers keep their original full view, including sandboxes outside
    this module's SEED. The shared sandbox fixture passes its precise case root.
    """
    return jj_user_config_state(root, sandbox_paths)


class TeamSandbox:
    def __init__(self, root, seed_root):
        self.root = root
        self.repo = root / "repo"
        self.team = root / "team"
        self.land_dir = self.team / "land"
        self.manifest = root / "fixture.toml"
        self.config = self.land_dir / "jj-config.toml"
        self.env = environment(root)
        shutil.copytree(seed_root / "repo", self.repo)
        remote = root / "remote.git"
        shutil.copytree(seed_root / "remote.git", remote)
        hooks = root / "empty-hooks"
        hooks.mkdir()
        self.git("config", "core.hooksPath", str(hooks))
        self.seed = self.git("rev-parse", "HEAD").stdout.strip()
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
        stdout, stderr = io.StringIO(), io.StringIO()
        code = 0
        with patch.dict(os.environ, self.env, clear=True), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                cl.main([str(self.manifest), *args])
            except SystemExit as exc:
                assert exc.code is None or isinstance(exc.code, int)
                code = exc.code or 0
        result = subprocess.CompletedProcess([LAND, self.manifest, *args], code,
                                             stdout.getvalue(), stderr.getvalue())
        assert result.returncode == expected, (
            f"{args}: expected {expected}, got {result.returncode}\n"
            f"{result.stdout}{result.stderr}"
        )
        return result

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
def sandbox(repository_seed):
    user_config = Path.home() / ".config" / "jj"
    with tempfile.TemporaryDirectory(dir=SEED.name, prefix="case-") as folder:
        root = Path(folder).resolve()
        before = config_state(user_config, sandbox_paths=(root,))
        try:
            yield TeamSandbox(root, repository_seed)
        finally:
            assert config_state(user_config, sandbox_paths=(root,)) == before, (
                "real command changed ~/.config/jj (R-27)"
            )


def test_switch_off_joins_legacy_wo_cut_to_git_worktree(sandbox):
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
    assert not (box.team / "zwt").exists()


def commit_request(box, name, path, contents):
    tree = box.cut(name)
    (tree / path).write_text(contents)
    box.jj("commit", "-m", name, cwd=tree)
    return tree


def initial_squash(box):
    tree = commit_request(box, "feature", "app/a.txt", "reviewed feature\n")
    box.land("join", "feature")
    assert not tree.exists()
    assert box.record("feature", "retired.json")["joined"]
    assert box.record("feature", "retired.json")["removed_by"] == "join"
    result = box.land("squash", "app", "-m", "reviewed app feature")
    verb, change, commit = result.stdout.split()
    assert verb == "squash"
    assert box.commit_id(change) == commit
    assert box.commit_id("zone/app") == commit
    assert box.jj("file", "show", "-r", change, "app/a.txt").stdout == "reviewed feature\n"
    assert box.commit_id(f"{change}-") == box.seed
    return change, commit
