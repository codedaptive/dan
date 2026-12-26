# codechi:test zut
import pytest

from dan.model.process import Result
from dan.runtime.git import git
from dan.testing.runtime import runtime_ports


@pytest.mark.parametrize("args,expected", [
    pytest.param(("ls-remote", "https://user:s3cr3t@host/o/r.git"), None, id="git-error-credentials"),
    pytest.param(("push", "-q", "https://host/o/r.git", "--delete", "x"),
                 "git push -q https://host/o/r.git --delete x failed in /repo:\nfatal: unable to access 'https://host/o/r.git/': denied",
                 id="git-push-clean-remote-credentials"),
])
def test_git(args, expected, shared_files):
    ports = runtime_ports(shared_files)
    ports.proc.programs["git"] = lambda request: (
        0, Result(1, stderr=b"fatal: unable to access 'https://user:s3cr3t@host/o/r.git/': denied")
    )
    with pytest.raises(SystemExit) as error:
        git(ports, "/repo", *args)
    if expected is not None:
        assert str(error.value) == expected
    assert "s3cr3t" not in str(error.value)
    assert "https://host/o/r.git" in str(error.value)
