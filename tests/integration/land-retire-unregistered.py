#!/opt/homebrew/bin/python3 -u
"""Retirement joins actual Git worktrees/archives; manifest checking joins both Team loaders."""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from quiet_seed import quiet_seed

ROOT = Path(__file__).resolve().parents[2]
LAND = str(ROOT / "bin" / "codeteam-land")
SEED = tempfile.TemporaryDirectory(prefix="land-retire-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               CODETEAM_SESSION="orc", CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, check=check, capture_output=True, text=True)


def build_seed(repo: Path) -> None:
    (repo / "A").mkdir(parents=True)
    (repo / "A" / "x").write_text("1\n")
    with patch.dict(os.environ, environment(Path(SEED.name) / "seed-home"), clear=True):
        git(repo, "init", "-q", "-b", "main")
        quiet_seed(repo)
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "i")
        git(repo, "branch", "integration")


def load(name: str, path: Path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    with patch.dict(os.environ, environment(Path(SEED.name) / "load-home"), clear=True):
        loader.exec_module(module)
    return module


# Register request trees and absolute hook paths only after copying the seed.
build_seed(SEED_REPO)
cl = load("cl_retire_unregistered", Path(LAND))
checker = load("check_manifests_retire", ROOT / "bin" / "codeteam-check-manifests")


@contextlib.contextmanager
def fixture():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as tmp:
        root = Path(tmp)
        repo = root / "repo"
        shutil.copytree(SEED_REPO, repo)
        home = root / "home"
        home.mkdir()
        team_root = root / "team"
        manifest = root / "team.toml"
        manifest.write_text(f'''repo = "{repo}"
integration = "integration"
worktree_root = "{team_root}"
[[lanes]]
name = "A"
path = "A"
[land]
check = ""
gates = ""
seed_index = false
notify = "true"
''')
        with patch.dict(os.environ, environment(home), clear=True):
            yield SimpleNamespace(root=root, repo=repo, team_root=team_root, manifest=manifest)


def land(case: SimpleNamespace, *args: str) -> subprocess.CompletedProcess:
    stdout, stderr = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            cl.main([str(case.manifest), *args])
        except SystemExit as exc:
            assert exc.code is None or isinstance(exc.code, int)
            code = exc.code or 0
    return subprocess.CompletedProcess([LAND, str(case.manifest), *args], code, stdout.getvalue(), stderr.getvalue())


def manifests(*args: str) -> subprocess.CompletedProcess:
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = checker.main(list(args))
    return subprocess.CompletedProcess([str(ROOT / "bin" / "codeteam-check-manifests"), *args],
                                       code, stdout.getvalue(), stderr.getvalue())


def test_cut_writes_a_real_work_order_record():
    with fixture() as case:
        result = land(case, "wo-cut", "A", "w1")
        assert result.returncode == 0 and (case.team_root / "land" / "wo" / "w1.json").exists(), result.stderr


def test_unregistered_plain_folder_requires_force_and_is_recorded_when_retired():
    with fixture() as case:
        folder = case.team_root / "wo" / "A" / "ghost"
        folder.mkdir(parents=True)
        (folder / "f").write_text("x")
        result = land(case, "wo-retire", "ghost")
        assert result.returncode != 0 and "--force" in result.stderr, result.stderr
        result = land(case, "wo-retire", "ghost", "--force")
        assert result.returncode == 0 and not folder.exists(), result.stdout + result.stderr
        assert (case.team_root / "land" / "wo" / "ghost.retired.json").exists()


def test_unregistered_git_worktree_is_removed_and_its_branch_archived():
    with fixture() as case:
        folder = case.team_root / "wo" / "A" / "half"
        git(case.repo, "worktree", "add", "-q", "-b", "wo/A/half", str(folder), "integration")
        result = land(case, "wo-retire", "half")
        assert result.returncode == 0 and not folder.exists(), result.stdout + result.stderr
        assert git(case.repo, "rev-parse", "-q", "--verify", "refs/archive/wo/half", check=False).returncode == 0


def test_a_retirement_name_without_a_folder_is_unknown():
    with fixture() as case:
        assert land(case, "wo-retire", "nothing").returncode != 0


def test_checkout_manifests_load_through_toml_and_both_team_loaders():
    with fixture():
        result = manifests()
        assert result.returncode == 0, result.stdout[-400:]


def test_manifest_checker_names_a_manifest_rejected_by_a_team_loader():
    with fixture() as case:
        bad = case.root / "bad"
        bad.mkdir()
        (bad / "x.toml").write_text(f'repo = "{case.repo}"\nmode = "lab"\n'
                                   '[[assistants]]\nname = "N"\ntier = "integration"\n')
        result = manifests(str(bad))
        assert result.returncode == 1 and "FAIL x.toml" in result.stdout, result.stdout


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
