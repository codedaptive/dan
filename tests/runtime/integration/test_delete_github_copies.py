# codechi:test zit
from io import StringIO

import pytest
from dan.model.process import Result
from dan.runtime.api_resume.branch_sweep import delete_github_copies


HEAD = ["git", "-C", "/repo", "push", "-q", "mirror", "--delete", "wo/cli/x"]
BACKUP = ["git", "-C", "/repo", "push", "-q", "mirror", "--delete", "refs/backup/wo/cli/x"]


@pytest.mark.parametrize("remote,head,backup,failing,expected,calls,lines,stderr", [
    pytest.param("", True, True, (), (False, False), [], [], "fatal: denied", id="off"),
    pytest.param("mirror", False, False, (), (False, False), [], [], "fatal: denied", id="neither"),
    pytest.param("mirror", True, False, (), (True, False), [HEAD], [], "fatal: denied", id="head"),
    pytest.param("mirror", False, True, (), (False, True), [BACKUP], [], "fatal: denied", id="backup"),
    pytest.param("mirror", True, True, (), (True, True), [HEAD, BACKUP], [], "fatal: denied", id="both"),
    pytest.param("mirror", True, True, ("wo/cli/x",), (False, True), [HEAD, BACKUP],
                 ["kept wo/cli/x on mirror"], "fatal: denied", id="head-fails"),
    pytest.param("mirror", True, True, ("refs/backup/wo/cli/x",), (True, False), [HEAD, BACKUP],
                 ["kept wo/cli/x on backup mirror"], "fatal: denied", id="backup-fails"),
    pytest.param("mirror", True, True, ("wo/cli/x", "refs/backup/wo/cli/x"), (False, False), [HEAD, BACKUP],
                 ["kept wo/cli/x on mirror", "kept wo/cli/x on backup mirror"], "fatal: denied", id="both-fail"),
    pytest.param("https://user:s3cr3t@host/o/r.git", True, False, ("wo/cli/x",), (False, False),
                 [["git", "-C", "/repo", "push", "-q", "https://user:s3cr3t@host/o/r.git", "--delete", "wo/cli/x"]],
                 ["kept wo/cli/x on https://host/o/r.git"],
                 "fatal: unable to access 'https://user:s3cr3t@host/o/r.git/': denied", id="head-credentials"),
    pytest.param("https://user:s3cr3t@host/o/r.git", False, True, ("refs/backup/wo/cli/x",), (False, False),
                 [["git", "-C", "/repo", "push", "-q", "https://user:s3cr3t@host/o/r.git", "--delete", "refs/backup/wo/cli/x"]],
                 ["https://host/o/r.git"],
                 "fatal: unable to access 'https://user:s3cr3t@host/o/r.git/': denied", id="backup-credentials"),
])
def test_delete_github_copies(runtime_session, remote, head, backup, failing, expected, calls, lines, stderr):
    seen = []
    out = StringIO()

    def git(request):
        seen.append(list(request.argv))
        return 0, Result(int(request.argv[-1] in failing), stderr=stderr.encode())

    runtime_session.ports.proc.programs["git"] = git
    runtime_session.ports.stdout = lambda: out
    assert delete_github_copies(runtime_session, "/repo", "wo/cli/x", head, backup, remote) == expected
    assert seen == calls
    output = out.getvalue().splitlines()
    assert len(output) == len(lines)
    for line, token in zip(output, lines):
        assert token in line
        assert "s3cr3t" not in line
