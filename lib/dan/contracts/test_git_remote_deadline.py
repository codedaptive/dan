# codechi:test zit
import pytest

from dan.model.errors import GitError


@pytest.mark.parametrize(
    "operation,args,timeout",
    [
        pytest.param("remote_refs", ("/repo", "origin"), 1.0, id="remote-refs-deadline"),
        pytest.param("push_ref", ("/repo", "origin", "refs/heads/main", "HEAD"), 1.0,
                     id="push-ref-deadline"),
        pytest.param("fetch_branch", ("/repo", "topic"), 1.0, id="fetch-branch-deadline"),
        pytest.param("remote_refs", ("/repo", "origin"), None, id="remote-refs-unbounded"),
        pytest.param("push_ref", ("/repo", "origin", "refs/heads/main", "HEAD"), None,
                     id="push-ref-unbounded"),
        pytest.param("fetch_branch", ("/repo", "topic"), None, id="fetch-branch-unbounded"),
    ],
)
def test_remote_deadline(slow_git, operation, args, timeout):
    if timeout is not None:
        with pytest.raises(GitError) as error:
            getattr(slow_git.git, operation)(*args, timeout=timeout)
        assert error.value.timeout == 1.0
        assert error.value.code is None
        assert slow_git.clock.monotonic() == 1.0
    else:
        expected = slow_git.expected if operation == "remote_refs" else None
        assert getattr(slow_git.git, operation)(*args, timeout=timeout) == expected
        assert slow_git.clock.monotonic() == 10.0
        if operation == "fetch_branch":
            assert slow_git.fetch_effect() == slow_git.expected_fetch
