# codechi:test zut
import pytest

from dan.model.process import Result
from dan.runtime.git import git
from dan.testing.runtime import runtime_ports


@pytest.mark.parametrize("remote", [
    pytest.param("https://user:s3cr3t@host/o/r.git", id="git-error-credentials"),
])
def test_git(remote, shared_files):
    ports = runtime_ports(shared_files)
    ports.proc.programs["git"] = lambda request: (
        0, Result(1, stderr=b"fatal: unable to access 'https://user:s3cr3t@host/o/r.git/': denied")
    )
    with pytest.raises(SystemExit) as error:
        git(ports, "/repo", "ls-remote", remote)
    assert "s3cr3t" not in str(error.value)
    assert "https://host/o/r.git" in str(error.value)
