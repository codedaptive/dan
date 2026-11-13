#!/opt/homebrew/bin/python3 -u
"""Reference-doc discovery and idle checks join core to actual Git (problems 26–28).

Problem 24's notice timing is measured in tests/validation/land-fixes.py.
The whole-repo planner assertion stays here pending its owner's unit coverage.
"""
import contextlib
import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
SEED = tempfile.TemporaryDirectory(prefix="land-fixes-seed-", dir=ROOT)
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
    for path, text in {"tests/test_a.py": "def test_a(): pass\n", "A/x.py": "x = 1\n",
                       "docs/reference/ARIA_MCP_SERVER_SPEC.md": "# spec\n"}.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text)
    with patch.dict(os.environ, environment(Path(SEED.name) / "seed-home"), clear=True):
        git(repo, "init", "-q", "-b", "main")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "init")
        git(repo, "branch", "integration")


build_seed(SEED_REPO)
loader = importlib.machinery.SourceFileLoader("cl_fixes", str(ROOT / "bin" / "codeteam-land"))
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
        team_root = root / "team"
        manifest = root / "team.toml"
        manifest.write_text(f'''repo = "{repo}"
integration = "integration"
worktree_root = "{team_root}"
[[lanes]]
name = "whole"
path = "."
[[lanes]]
name = "aria-mcp-server"
path = "A"
[land]
check = ""
gates = ""
notify = "true"
bob_notify = "true"
''')
        with patch.dict(os.environ, environment(home), clear=True):
            yield SimpleNamespace(root=root, repo=repo, team_root=team_root,
                                  team=cl.Team(manifest, create=True))


def test_whole_repo_lane_has_no_own_test_step():
    with fixture() as case:
        assert cl.zone_tests(case.team, str(case.repo), "whole", "full") == []


def test_reference_docs_join_guard_lane_walls_and_git_tracked_paths():
    with fixture() as case:
        folder = case.team_root / "team"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "team.json").write_text(json.dumps({
            "lanes": {"whole": {"path": "."}, "aria-mcp-server": {"path": "A"}},
        }))
        docs = cl.zone_docs(case.team, str(case.repo), "aria-mcp-server")
        assert "docs/reference/ARIA_MCP_SERVER_SPEC.md" in docs, docs


def test_idle_check_joins_git_status_without_inspecting_ignored_files():
    with fixture() as case:
        tree = case.root / "big"
        git(case.repo, "worktree", "add", "-q", "-b", "wo/x", str(tree), "integration")
        (tree / ".gitignore").write_text("junk/\n")
        for i in range(2000):
            (tree / "junk" / f"d{i % 50}").mkdir(parents=True, exist_ok=True)
            (tree / "junk" / f"d{i % 50}" / f"f{i}").write_text("x")
        case.team.save_wo({"wo": "x", "zone": "aria-mcp-server", "tree": str(tree), "branch": "wo/x"})
        calls = []
        real_stat = Path.stat

        def counting_stat(self, *args, **kwargs):
            calls.append(self)
            return real_stat(self, *args, **kwargs)

        with patch.object(Path, "stat", counting_stat):
            cl.clean_idle(case.team)
        assert not any("junk" in str(path) for path in calls), len(calls)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
