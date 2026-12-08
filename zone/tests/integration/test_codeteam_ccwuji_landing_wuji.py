"""Builds the isolated Wuji repository that test_codeteam_ccwuji_landing_real.py lands against.

A helper for test_codeteam_ccwuji_landing_real.py, which loads it by path; it holds no tests. It carries a test_ name
because the lane's walls allow that name here; conftest.py's collect_ignore keeps folder runs off it.
"""

import codeteam_jj as layer


def wuji(root, patch, sandbox):
    config, command, call, make_repo = sandbox
    # Any jj start fails the test: under ccwuji no jj runs.
    patch.setattr(layer, "JJ", str(root / "no-jj"))
    repo = make_repo("Test", ("a", "b"), ("integration", "zone/a", "zone/b"), content="base\n", remote="remote.git")
    request = root / "request"
    call(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
         "--zone", "a=a", "--zone", "b=b", "--require-none", "--actor", "test")
    call(repo, "folder", "request", "a", "r1", str(request), "--paths", "a", "--actor", "test")
    (request / "a/file").write_text("request work\n")
    call(request, "save", "work")
    return repo, request, config, command, call
