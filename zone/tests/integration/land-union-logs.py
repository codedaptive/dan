#!/opt/homebrew/bin/python3 -u
"""codeteam-land's installed union policy works with Git in independent worktrees."""
import contextlib
import importlib.machinery
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "integration"))
from quiet_seed import quiet_seed

ROOT = Path(__file__).resolve().parents[3]
SEED = tempfile.TemporaryDirectory(prefix="land-union-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


def build_seed(repo: Path) -> None:
    repo.mkdir()
    with patch.dict(os.environ, environment(Path(SEED.name) / "seed-home"), clear=True):
        git(repo, "init", "-q", "-b", "main")
        quiet_seed(repo)
        (repo / "DECISIONS.md").write_text("a\n")
        git(repo, "add", "DECISIONS.md")
        git(repo, "commit", "-qm", "initial")
        git(repo, "branch", "integration")


# Copy history before install-hook writes an absolute hook path or a worktree exists.
build_seed(SEED_REPO)
loader = importlib.machinery.SourceFileLoader("cl_union_logs", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = cl
with patch.dict(os.environ, environment(Path(SEED.name) / "load-home"), clear=True):
    loader.exec_module(cl)


@contextlib.contextmanager
def fixture():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as tmp:
        root = Path(tmp)
        repo = root / "repo"
        shutil.copytree(SEED_REPO, repo)
        home = root / "home"
        home.mkdir()
        manifest = root / "team.toml"
        manifest.write_text(f'repo = "{repo}"\nintegration = "integration"\n'
                            f'worktree_root = "{root / "team"}"\n'
                            '[[lanes]]\nname = "A"\npath = "A"\n[land]\ncheck = ""\n')
        with patch.dict(os.environ, environment(home), clear=True):
            yield SimpleNamespace(root=root, repo=repo, manifest=manifest)


def install_hook(case: SimpleNamespace) -> None:
    # Keep the command parser, Team, hook generator and actual Git configuration together.
    assert cl.main([str(case.manifest), "install-hook"]) is None


def test_installed_union_policy_merges_entries_from_two_git_worktrees():
    with fixture() as case:
        install_hook(case)
        other = case.root / "x"
        git(case.repo, "worktree", "add", "-q", "-b", "x", str(other), "main")
        with (other / "DECISIONS.md").open("a") as log:
            log.write("b\n")
        git(other, "commit", "-qam", "b")
        git(case.repo, "checkout", "-q", "-b", "y")
        with (case.repo / "DECISIONS.md").open("a") as log:
            log.write("c\n")
        git(case.repo, "commit", "-qam", "c")
        merged = git(case.repo, "merge", "-q", "--no-edit", "x")
        assert merged.returncode == 0
        assert (case.repo / "DECISIONS.md").read_text().split() == ["a", "c", "b"]


def test_reinstall_removes_old_rulings_union_policy_from_git_attributes():
    with fixture() as case:
        install_hook(case)
        attrs = case.repo / ".git" / "info" / "attributes"
        attrs.write_text(attrs.read_text().replace("CHANGELOG.md merge=union\n",
                                                  "CHANGELOG.md merge=union\nRULINGS.md merge=union\n", 1))
        install_hook(case)
        result = git(case.repo, "check-attr", "merge", "--", "docs/RULINGS.md", "docs/CHANGELOG.md").stdout
        assert "RULINGS.md: merge: unspecified" in result
        assert "CHANGELOG.md: merge: union" in result
        assert attrs.read_text().count("merge=union") == 3


def test_install_keeps_product_changelog_policy_and_unions_decisions_in_git():
    # Orc-Moot #3998 / D358: product policy must not be overridden in info/attributes.
    with fixture() as case:
        (case.repo / ".gitattributes").write_text("**/docs/CHANGELOG.md merge=union\n*.png binary\n")
        git(case.repo, "add", ".gitattributes")
        git(case.repo, "commit", "-qm", "product policy")
        install_hook(case)
        result = git(case.repo, "check-attr", "merge", "--", "CHANGELOG.md",
                     "docs/reference/X_SPEC_CHANGELOG.md", "docs/CHANGELOG.md", "DECISIONS.md").stdout
        assert result.splitlines() == [
            "CHANGELOG.md: merge: unspecified",
            "docs/reference/X_SPEC_CHANGELOG.md: merge: unspecified",
            "docs/CHANGELOG.md: merge: union",
            "DECISIONS.md: merge: union",
        ]
        attrs = case.repo / ".git" / "info" / "attributes"
        assert attrs.exists()
        assert "CHANGELOG" not in attrs.read_text()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
