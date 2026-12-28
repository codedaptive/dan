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
    if case in ("edited", "saved"):
        checkout.write("pkg/a.py", "value = 2\n")
    if case == "saved":
        git.stage(repo)
        git.commit(repo, "edit a")
    if case == "untracked":
        checkout.write("pkg/new.py", "new = True\n")
    if case == "snapshot":
        assert git.snapshot_tree(repo) == git.resolve(repo, "HEAD^{tree}")
    head = git.resolve(repo)
    assert (head != base) is (case == "saved")
    assert commit_state(p.cwd, ports=p) == (head, clean)
