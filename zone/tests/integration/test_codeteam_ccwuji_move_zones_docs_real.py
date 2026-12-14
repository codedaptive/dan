from shutil import which

import pytest
from dan.program.wujiflow import workflow

layer = workflow(binary=which("ccwuji"))


@pytest.mark.parametrize("ccwuji_sandbox", [(0, 9, 5)], indirect=True, ids=["ccwuji-0.9.5"])
def test_move_zones_docs_publish(ccwuji_sandbox):
    root, git, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a", "b", "docs"), ("integration", "zone/a", "zone/b"), remote="remote.git")
    ccwuji(repo, "init", "--floor-bytes", "0", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "a=a", "--zone", "b=b", "--require-none", "--actor", "test")
    folders = {"zone/a": root / "zone-a", "zone/b": root / "zone-b"}
    for zone, folder in folders.items():
        ccwuji(repo, "folder", "zone", zone.removeprefix("zone/"), str(folder), "--actor", "test")
    request = root / "docs-request"
    ccwuji(repo, "folder", "request", "a", "docs-r1", str(request), "--paths", "docs", "--actor", "test")
    (request / "docs/file").write_text("documentation update\n")
    ccwuji(request, "save", "docs update")
    squash = ccwuji(repo, "squash", "a", "--only", "docs-r1", "--message=docs update", "--actor", "test")
    assert squash["ref"] == "refs/wuji/request-squash/a/docs-r1"
    trailer = git(repo, "git", "log", "-1", "--format=%(trailers:key=Wuji-Change-Id,valueonly)", squash["commit"])
    assert trailer and trailer == squash["change_id"]
    ccwuji(repo, "land", squash["commit"], "--actor", "test")
    before = git(repo, "git", "rev-parse", "main")
    ccwuji(repo, "publish", "--no-push", "--actor", "test")
    origin = git(repo, "git", "rev-parse", "main")
    assert origin != before
    assert git(repo, "git", "show", "main:docs/file") == "documentation update"
    result = layer.move_zones(repo, "main", folders, published=None)
    assert [result[zone].status for zone in folders] == ["moved", "moved"]
    for zone in folders:
        git(repo, "git", "merge-base", "--is-ancestor", origin, zone)
