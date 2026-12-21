# codechi:test zit
"""Commit and cleanliness in a sparse request with saved or private edits."""
import pytest
from dan.zone.commit_state import commit_state


@pytest.mark.parametrize("case,clean", [
    ("cut", True),
    ("edited", False),
    ("saved", True),
    ("untracked", False),
    ("snapshot", True),
])
def test_commit_state(checkout, case, clean):
    p, git, repo = checkout.ports, checkout.git, checkout.repo
    checkout.write("pkg/a.py", "value = 1\n")
    git.stage(repo)
    base = git.commit(repo, "initial request")
    git.working(repo).sparse = ("pkg",)
    p.wuji.initialize(p.root, "main", "integration", {"pkg": ["pkg"]})
    p.wuji.request_folder(p.root, "pkg", "r1", p.cwd, ("pkg",))
    if case in ("edited", "saved"):
        checkout.write("pkg/a.py", "value = 2\n")
        p.wuji.write(p.cwd, "pkg/a.py", "value = 2\n")
    if case == "saved":
        saved = p.wuji.save(p.cwd, (), "edit a")
        assert saved["written"]
        git.stage(repo)
        git.commit(repo, "edit a")
    if case == "untracked":
        checkout.write("pkg/new.py", "new = True\n")
    if case == "snapshot":
        assert git.snapshot_tree(repo) == git.resolve(repo, "HEAD^{tree}")
    head = git.resolve(repo)
    assert (head != base) is (case == "saved")
    assert commit_state(p.cwd, ports=p) == (head, clean)
