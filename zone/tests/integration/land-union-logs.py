#!/opt/homebrew/bin/python3 -u
"""codeteam-land's installed union policy works with Git in independent worktrees."""
import contextlib
import importlib
import os
import shutil
import sys
import tempfile
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "integration"))
from quiet_seed import quiet_seed

setup = importlib.import_module("land-v55-setup")

ROOT = Path(__file__).resolve().parents[3]
SEED = tempfile.TemporaryDirectory(prefix="land-union-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"


environment = partial(setup.environment, **setup.COMMITTER)
git = setup.git


def build_seed(repo: Path) -> None:
    repo.mkdir()
    with patch.dict(os.environ, environment(Path(SEED.name) / "seed-home"), clear=True):
        git(repo, "init", "-q", "-b", "main")
        quiet_seed(repo)
        (repo / "CHANGELOG.md").write_text("a\n")
        git(repo, "add", "CHANGELOG.md")
        git(repo, "commit", "-qm", "initial")
        git(repo, "branch", "integration")


# Copy history before install-hook writes an absolute hook path or a worktree exists.
build_seed(SEED_REPO)
cl = setup.load_entry("cl_union_logs", run=None, env=environment(Path(SEED.name) / "load-home"), clear=True, register=True)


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
        with (other / "CHANGELOG.md").open("a") as log:
            log.write("b\n")
        git(other, "commit", "-qam", "b")
        git(case.repo, "checkout", "-q", "-b", "y")
        with (case.repo / "CHANGELOG.md").open("a") as log:
            log.write("c\n")
        git(case.repo, "commit", "-qam", "c")
        merged = git(case.repo, "merge", "-q", "--no-edit", "x")
        assert merged.returncode == 0
        assert (case.repo / "CHANGELOG.md").read_text().split() == ["a", "c", "b"]


@pytest.mark.parametrize("old_log", ["RULINGS.md", "DECISIONS.md"])
def test_reinstall_removes_old_union_policy_from_git_attributes(old_log):
    with fixture() as case:
        install_hook(case)
        attrs = case.repo / ".git" / "info" / "attributes"
        attrs.write_text(attrs.read_text().replace("CHANGELOG.md merge=union\n",
                                                  f"CHANGELOG.md merge=union\n{old_log} merge=union\n", 1))
        install_hook(case)
        result = git(case.repo, "check-attr", "merge", "--", f"docs/{old_log}", "docs/CHANGELOG.md").stdout
        assert f"docs/{old_log}: merge: unspecified" in result
        assert "CHANGELOG.md: merge: union" in result
        assert attrs.read_text().count("merge=union") == 2


def test_install_keeps_product_changelog_policy_and_leaves_decisions_unspecified_in_git():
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
            "DECISIONS.md: merge: unspecified",
        ]
        attrs = case.repo / ".git" / "info" / "attributes"
        assert attrs.exists()
        assert "CHANGELOG" not in attrs.read_text()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
