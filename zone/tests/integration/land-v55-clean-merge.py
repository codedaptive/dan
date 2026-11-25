"""Stage 2 walls distinguish a clean integration merge from a hand-edited merge."""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
from pathlib import Path
from unittest.mock import patch

import pytest

_loader = importlib.machinery.SourceFileLoader("land_v55_clean_setup", str(Path(__file__).with_name("land-v55-setup.py")))
setup = importlib.util.module_from_spec(importlib.util.spec_from_loader(_loader.name, _loader))
_loader.exec_module(setup)

pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only; run with CODETEAM_TEST_GROUP=integration")


@pytest.mark.parametrize("hand_edit", [pytest.param(False, id="clean-merge"), pytest.param(True, id="hand-edit")])
def test_checked_members_clean_integration_merge(tmp_path, hand_edit):
    home = tmp_path / "home"
    home.mkdir()
    env = setup.environment(home, **setup.COMMITTER, CODETEAM_LAND_TOOL="1")
    cl = setup.load_entry("cl_clean_integration_merge", run=None, env=env, clear=True, register=True)
    git = setup.git_out
    with patch.dict(os.environ, env, clear=True):
        repo = tmp_path / "repo"
        repo.mkdir()
        git(repo, "init", "-q", "-b", "main")
        (repo / "B").mkdir()
        (repo / "B/shared.txt").write_text("\n".join(f"line {n}" for n in range(1, 13)) + "\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "base")
        git(repo, "branch", "integration")
        git(repo, "branch", "landing")
        git(repo, "checkout", "-q", "integration")
        manifest = tmp_path / "team.toml"
        manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                            '[[lanes]]\nname = "A"\npath = "A"\n'
                            '[[lanes]]\nname = "B"\npath = "B"\n'
                            '[land]\ndocs_only_suffixes = [".txt"]\n')
        team = cl.Team(manifest)
        trees = {zone: tmp_path / zone for zone in ("A", "B")}
        for zone in ("A", "B"):
            git(repo, "worktree", "add", "-q", "-b", f"wo/{zone}", str(trees[zone]), "integration")
        shared_b = trees["B"] / "B/shared.txt"
        shared_b.write_text(shared_b.read_text().replace("line 1\n", "B top\n"))
        git(trees["B"], "add", ".")
        git(trees["B"], "commit", "-qm", "B top")
        (trees["A"] / "A").mkdir()
        (trees["A"] / "A/a.txt").write_text("A work\n")
        git(trees["A"], "add", ".")
        git(trees["A"], "commit", "-qm", "A work")
        git(trees["A"], "merge", "-q", "--no-ff", "--no-edit", "wo/B")
        shared_integration = repo / "B/shared.txt"
        shared_integration.write_text(shared_integration.read_text().replace("line 12\n", "integration bottom\n"))
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "integration bottom")
        git(trees["A"], "merge", "-q", "--no-ff", "--no-commit", "integration")
        if hand_edit:
            shared_a = trees["A"] / "B/shared.txt"
            shared_a.write_text(shared_a.read_text().replace("line 6\n", "A middle edit\n"))
            git(trees["A"], "add", "B/shared.txt")
        git(trees["A"], "commit", "-qm", "merge integration")
        assert "B/shared.txt" in git(trees["A"], "diff-tree", "-c", "--name-only", "HEAD")
        for zone, name in (("A", "wa"), ("B", "wb")):
            team.save_wo({"wo": name, "zone": zone, "tree": str(trees[zone]), "branch": f"wo/{zone}"})
        stderr = io.StringIO()
        members = None
        with contextlib.redirect_stderr(stderr):
            try:
                members = cl.checked_members(team, ["wa", "wb"])
            except SystemExit:
                pass
        if hand_edit:
            assert members is None, stderr.getvalue()
            assert "walls" in stderr.getvalue()
            assert "B/shared.txt" in stderr.getvalue()
        else:
            assert members is not None, stderr.getvalue()
            assert [rec["wo"] for rec, _ in members] == ["wa", "wb"]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
