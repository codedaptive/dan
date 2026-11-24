"""Stage 2 checks a member's own files against its walls: not the files it merged from a --with partner's tip, but
its own outside-walls edit even when the partner merged it, a side-branch edit both merged, a lane outside the set
that a partner merged, and a lone member's merged-in files too."""
import contextlib
import importlib
import io
import os
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-setup")


@pytest.mark.parametrize(
    "merge_into,names,outside,refused_file",
    [
        pytest.param("A", ["wa", "wb"], False, None, id="partner-merged-in-set"),
        pytest.param("A", ["wa"], False, "B/b.txt", id="partner-merged-alone"),
        pytest.param("B", ["wa", "wb"], True, "B/x.txt", id="own-outside-merged-by-partner"),
        pytest.param("side", ["wa", "wb"], False, "B/x.txt", id="side-branch-own-edit-partner-merged"),
        pytest.param("C", ["wa", "wb"], False, "C/c.txt", id="outside-lane-via-partner"),
    ],
)
def test_checked_members_partner_merge_walls(tmp_path, merge_into, names, outside, refused_file):
    repo = tmp_path / "repo"
    repo.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    env = setup.environment(home, **setup.COMMITTER, CODETEAM_LAND_TOOL="1")
    cl = setup.load_entry("cl_set_partner_walls", run=None, env=env, clear=True, register=True)
    git = setup.git_out

    with patch.dict(os.environ, env, clear=True):
        git(repo, "init", "-q", "-b", "main")
        git(repo, "commit", "-q", "--allow-empty", "-m", "base")
        git(repo, "branch", "integration")
        git(repo, "branch", "landing")
        manifest = tmp_path / "team.toml"
        manifest.write_text(
            f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
            '[[lanes]]\nname = "A"\npath = "A"\n'
            '[[lanes]]\nname = "B"\npath = "B"\n'
            '[[lanes]]\nname = "C"\npath = "C"\n'
            '[land]\ndocs_only_suffixes = [".txt"]\n'
        )
        team = cl.Team(manifest)
        trees = {zone: tmp_path / zone for zone in ("A", "B")}
        for zone in ("A", "B"):
            git(repo, "worktree", "add", "-q", "-b", f"wo/{zone}", str(trees[zone]), "integration")
            path = trees[zone] / zone / f"{zone.lower()}.txt"
            path.parent.mkdir()
            path.write_text(f"{zone} work\n")
            git(trees[zone], "add", ".")
            git(trees[zone], "commit", "-qm", f"{zone} work")
        if outside:
            path = trees["A"] / "B" / "x.txt"
            path.parent.mkdir()
            path.write_text("A outside edit\n")
            git(trees["A"], "add", "B/x.txt")
            git(trees["A"], "commit", "-qm", "A outside edit")
        if merge_into == "side":
            side = tmp_path / "side"
            git(repo, "worktree", "add", "-q", "-b", "side", str(side), "wo/A")
            (side / "B").mkdir()
            (side / "B/x.txt").write_text("A side branch edit\n")
            git(side, "add", "B/x.txt")
            git(side, "commit", "-qm", "A side branch edit")
            for zone in ("A", "B"):
                git(trees[zone], "merge", "-q", "--no-ff", "--no-edit", "side")
        else:
            if merge_into == "C":
                tree_c = tmp_path / "C"
                git(repo, "worktree", "add", "-q", "-b", "wo/C", str(tree_c), "integration")
                (tree_c / "C").mkdir()
                (tree_c / "C/c.txt").write_text("C work\n")
                git(tree_c, "add", "C/c.txt")
                git(tree_c, "commit", "-qm", "C work")
                git(trees["B"], "merge", "-q", "--no-ff", "--no-edit", "wo/C")
            target = "A" if merge_into == "C" else merge_into
            other = "B" if target == "A" else "A"
            git(trees[target], "merge", "-q", "--no-ff", "--no-edit", f"wo/{other}")
        for zone, name in (("A", "wa"), ("B", "wb")):
            if name in names:
                team.save_wo({"wo": name, "zone": zone, "tree": str(trees[zone]), "branch": f"wo/{zone}"})

        stderr = io.StringIO()
        members = None
        with contextlib.redirect_stderr(stderr):
            try:
                members = cl.checked_members(team, names)
            except SystemExit:
                pass
        assert (members is None) == (refused_file is not None), stderr.getvalue()
        if refused_file is not None:
            assert "walls" in stderr.getvalue()
            assert refused_file in stderr.getvalue()
        else:
            assert [rec["wo"] for rec, _ in members] == ["wa", "wb"]
