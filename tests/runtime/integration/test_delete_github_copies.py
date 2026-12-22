# codechi:test zit
from io import StringIO

import pytest
from dan.model.process import Result
from dan.runtime.api_resume.branch_sweep import delete_github_copies


HEAD = ["git", "-C", "/repo", "push", "-q", "mirror", "--delete", "wo/cli/x"]
BACKUP = ["git", "-C", "/repo", "push", "-q", "mirror", "--delete", "refs/backup/wo/cli/x"]


@pytest.mark.parametrize("remote,head,backup,failing,expected,calls,lines", [
    ("", True, True, (), (False, False), [], []),
    ("mirror", False, False, (), (False, False), [], []),
    ("mirror", True, False, (), (True, False), [HEAD], []),
    ("mirror", False, True, (), (False, True), [BACKUP], []),
    ("mirror", True, True, (), (True, True), [HEAD, BACKUP], []),
    ("mirror", True, True, ("wo/cli/x",), (False, True), [HEAD, BACKUP],
     ["  kept wo/cli/x on GitHub: deleting it there failed (fatal: denied)"]),
    ("mirror", True, True, ("refs/backup/wo/cli/x",), (True, False), [HEAD, BACKUP],
     ["  kept wo/cli/x on backup mirror: deleting refs/backup/wo/cli/x there failed (fatal: denied)"]),
    ("mirror", True, True, ("wo/cli/x", "refs/backup/wo/cli/x"), (False, False), [HEAD, BACKUP],
     ["  kept wo/cli/x on GitHub: deleting it there failed (fatal: denied)",
      "  kept wo/cli/x on backup mirror: deleting refs/backup/wo/cli/x there failed (fatal: denied)"]),
], ids=["off", "neither", "head", "backup", "both", "head-fails", "backup-fails", "both-fail"])
def test_delete_github_copies(runtime_session, remote, head, backup, failing, expected, calls, lines):
    seen = []
    out = StringIO()

    def git(request):
        seen.append(list(request.argv))
        return 0, Result(int(request.argv[-1] in failing), stderr=b"fatal: denied")

    runtime_session.ports.proc.programs["git"] = git
    runtime_session.ports.stdout = lambda: out
    assert delete_github_copies(runtime_session, "/repo", "wo/cli/x", head, backup, remote) == expected
    assert seen == calls
    assert out.getvalue().splitlines() == lines
