"""Sandbox: one real jj/Git sandbox, its repo, bare remote.git, jj.toml and empty-hooks under one root.

Beside it, the underscore helpers that test_codeteam_jj_real.py's `sandbox` and `module_sandbox` fixtures build on
(test_codeteam_jj_real.py calls `_built_sandbox` and binds `_isolate`, which conftest.py's seed builder uses through it):
`_isolate` sets the env real jj and git read in a sandbox, `_built_sandbox` copies conftest.py's session seed
(jj_real_seed) into a fresh folder under TEAM_ROOT/sandbox and points origin at the copy's remote.git, and
`_user_config_kept` fails a block that changes ~/.config/jj/config.toml or a repos entry naming the sandbox (R-27).

This is a helper, not a test file: its name starts test_codeteam_ because the shared lane's walls allow that name
here, and conftest.py's collect_ignore keeps pytest's folder runs off it. It loads codeteam_jj and
jj_user_config_state by path and never imports test_codeteam_jj_real.py, which loads it.
"""
from contextlib import contextmanager
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
TEAM_ROOT = Path.home() / "devlop" / "team-codeteam-jj"
JJ = "/opt/homebrew/bin/jj"
# 300 s: each git or jj call works on a sandbox repo of a few commits and returns in seconds, so the bound leaves a
# busy machine room many times over; it is there to end a call that never returns.
RUN_BOUND = 300


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


jj_folders = _load("codeteam_jj_real_tests", REPO_ROOT / "share" / "codeteam_jj.py")
jj_state = _load("jj_user_config_state_real_tests", REPO_ROOT / "tests" / "integration" / "jj_user_config_state.py")
# What a sandbox copies from the seed; Sandbox makes empty-hooks itself.
SEEDED = ("repo", "remote.git", "jj.toml", "git-global")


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


def _isolate(patch, box):
    """Set, through patch, the env real jj and git use in box: no GIT_* or JJ_* from a live team, git's global file
    box.root/git-global, jj's config box.config and its per-repo folder beside it. HOME stays untouched."""
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_")):
            patch.delenv(key)
    patch.setenv("GIT_CONFIG_GLOBAL", str(box.root / "git-global"))
    patch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    patch.setenv("GIT_TERMINAL_PROMPT", "0")
    patch.setenv("JJ_CONFIG", str(box.config))
    patch.setenv("XDG_CONFIG_HOME", str(box.config.parent / jj_folders.CONFIG_HOME))
    patch.setenv("LC_ALL", "C")


@contextmanager
def _built_sandbox(patch, seed):
    """Yield a Sandbox under TEAM_ROOT/sandbox copied from seed, jj_real_seed's (folder, commit), its env set through
    patch and box.seed the seed commit."""
    folder, commit = seed
    with tempfile.TemporaryDirectory(
        dir=TEAM_ROOT / "sandbox", prefix="jj-folders-integration-",
    ) as temp:
        root = Path(temp).resolve()
        with _user_config_kept(Path.home() / ".config" / "jj", root):
            box = Sandbox(root)
            _isolate(patch, box)
            for name in SEEDED:
                source = folder / name
                if source.is_dir():
                    shutil.copytree(source, root / name, symlinks=True)
                else:
                    shutil.copy2(source, root / name)
            # origin's url is the one absolute path the seed holds.
            box.git("remote", "set-url", "origin", str(box.remote))
            box.seed = commit
            yield box
