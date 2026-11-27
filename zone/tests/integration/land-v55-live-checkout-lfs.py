"""Promotion preserves clean LFS files (smudged or holding the pointer) and refuses other changes."""
import importlib
import os
import sys
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
live = importlib.import_module("land-v55-live-checkout-setup")
promoted_checkout = live.promoted_checkout
LFS_CONTENT = live.LFS_CONTENT

pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only; run with CODETEAM_TEST_GROUP=integration")


@pytest.mark.parametrize("promoted_checkout,content,moves,staged", [
    pytest.param("smudged-lfs", LFS_CONTENT, True, False, id="smudged-lfs"),
    pytest.param("unsmudged-pointer", live.lfs_pointer(LFS_CONTENT).encode(), True, False, id="unsmudged-pointer"),
    pytest.param("lfs-content-differs", b"THE STORED OBJECT\n", False, False, id="lfs-content-differs"),
    pytest.param("unsmudged-other-pointer", live.lfs_pointer(b"THE STORED OBJECT\n").encode(), False, False,
                 id="unsmudged-other-pointer"),
    pytest.param("base-changes-pointer", LFS_CONTENT, False, False, id="base-changes-pointer"),
    pytest.param("staged-lfs", LFS_CONTENT, False, True, id="staged-lfs"),
], indirect=["promoted_checkout"])
def test_promote_lfs_checkout(promoted_checkout, content, moves, staged):
    case = promoted_checkout
    path = case.repo / "app/asset.bin"
    path.write_bytes(content)
    if staged:
        setup.git_out(case.repo, "add", "app/asset.bin")
    assert setup.git(case.repo, "status", "--porcelain").stdout.splitlines() == [
        "M  app/asset.bin" if staged else " M app/asset.bin"]
    if moves:
        case.jj("status")
        assert setup.git(case.repo, "status", "--porcelain").stdout.splitlines() == [" M app/asset.bin"]

    case.cl.move_live_checkout(case.team, case.old, case.new)

    assert case.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id") == (case.new if moves else case.old)
    assert path.read_bytes() == content
    if moves:
        case.team.notify.assert_not_called()
        assert case.jj("log", "--no-graph", "-r", 'files("app/asset.bin") & ~::@', "-T", "commit_id") == ""
    else:
        case.team.notify.assert_called_once()
        recipient, kind, text = case.team.notify.call_args.args
        assert (recipient, kind) == ("Skippy", "NOTE")
        assert "app/asset.bin" in text.split()


def test_promote_moves_smudged_lfs_git_product_checkout(tmp_path, monkeypatch):
    cl = setup.land_module(monkeypatch, tmp_path, "cl_promote_git_lfs")
    with setup.v55_team(tmp_path, cl, land_extra='orchestrator = "Skippy"\n') as team:
        monkeypatch.setenv("CODETEAM_MANIFEST", str(team.manifest))
        monkeypatch.setattr(cl, "HERE", tmp_path / "other-checkout" / "bin")
        team.notify = Mock()
        (team.repo / ".gitattributes").write_text("*.bin filter=lfs diff=lfs merge=lfs -text\n")
        path = team.repo / "app/asset.bin"
        path.write_text(live.lfs_pointer(LFS_CONTENT))
        setup.git_out(team.repo, "add", ".")
        setup.git_out(team.repo, "commit", "-qm", "old LFS pointer")
        old = setup.git_out(team.repo, "rev-parse", "HEAD")
        (team.repo / "app/a.txt").write_text("promoted\n")
        setup.git_out(team.repo, "add", ".")
        setup.git_out(team.repo, "commit", "-qm", "promoted product")
        new = setup.git_out(team.repo, "rev-parse", "HEAD")
        setup.git_out(team.repo, "checkout", "--detach", old)
        path.write_bytes(LFS_CONTENT)
        assert setup.git(team.repo, "status", "--porcelain").stdout.splitlines() == [" M app/asset.bin"]

        cl.move_live_checkout(team, old, new)

        assert setup.git_out(team.repo, "rev-parse", "HEAD") == new
        assert path.read_bytes() == LFS_CONTENT
        team.notify.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
