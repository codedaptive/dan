# codechi:test zit
from dan.model.process import Result
from types import SimpleNamespace
from io import StringIO

import pytest

V55 = {"land": {"v55": True}}
V54 = [{}, {"land": {}}, {"land": {"v55": False}}, {"land": {"v55": "true"}}]


@pytest.fixture
def git_calls(runtime_session):
    state = SimpleNamespace(calls=[], output=StringIO(), returncode=0, stdout="")

    def fake(request):
        _, _, repo, *args = request.argv
        args = tuple(args)
        state.calls.append((repo, *args))
        if args[:2] == ("remote", "get-url"):
            return 0, Result(0, args[-1].encode())
        return 0, Result(state.returncode, state.stdout.encode())

    runtime_session.ports.proc.programs["git"] = fake
    runtime_session.ports.stdout = lambda: state.output
    return state


@pytest.mark.parametrize(
    "manifest,returncode,stdout,expected_warnings,expected_calls,check_return,remote",
    [
        pytest.param(V55, 0, "abc refs/backup/lane/cli\n", [], [], False, "", id="off"),
        pytest.param(V55, 0, "abc refs/backup/lane/cli\n", ["mirror has a backup of lane/cli at refs/backup/lane/cli; delete it with: git push mirror --delete refs/backup/lane/cli"], [("test-repo", "ls-remote", "mirror", "refs/heads/lane/cli", "refs/backup/lane/cli")], False, "mirror", id="named"),
        pytest.param(V55, 0, "abc refs/backup/lane/cli\n", ["https://host/o/r.git has a backup of lane/cli at refs/backup/lane/cli; delete it with: git push https://host/o/r.git --delete refs/backup/lane/cli"], None, False, "https://user:tok@host/o/r.git", id="credentials"),
        pytest.param(V55, 0, "", [], [("test-repo", "ls-remote", "mirror", "refs/heads/lane/cli", "refs/backup/lane/cli")], True, "mirror", id="v55_exact_git_call"),
        pytest.param(V55, 0, "abc123\trefs/backup/lane/cli\n", ["mirror has a backup of lane/cli at refs/backup/lane/cli; delete it with: git push mirror --delete refs/backup/lane/cli"], None, False, "mirror", id="v55_backup_only"),
        pytest.param(V55, 0, "abc123\trefs/backup/lane/cli\n", ["https://host.example/team/m.git has a backup of lane/cli at refs/backup/lane/cli; delete it with: git push https://host.example/team/m.git --delete refs/backup/lane/cli"], None, False, "https://user:tok3n@host.example/team/m.git", id="credentials-redacted"),
        pytest.param(V55, 0, "abc123\trefs/heads/lane/cli\n", ["mirror has a backup of lane/cli at refs/heads/lane/cli; delete it on GitHub when you no longer want it"], None, False, "mirror", id="v55_head_only"),
        pytest.param(V55, 2, "", [], None, False, "mirror", id="v55_neither_on_error"),
        pytest.param(V55, 0, "", [], None, False, "mirror", id="v55_empty_success"),
        pytest.param(V55, 2, "abc123\trefs/backup/lane/cli\n", [], None, False, "mirror", id="v55_error_with_matching_output"),
        pytest.param(V55, 0, "abc123\trefs/backup/lane/cli\ndef456\trefs/heads/lane/cli\n", [
            "mirror has a backup of lane/cli at refs/heads/lane/cli, refs/backup/lane/cli; "
            "delete refs/heads/lane/cli on GitHub when you no longer want it, and delete refs/backup/lane/cli "
            "with: git push mirror --delete refs/backup/lane/cli"
        ], None, False, "mirror", id="v55_both_in_canonical_order"),
        pytest.param(V55, 0, "abc123\trefs/backup/x/refs/heads/lane/cli\ndef456\trefs/backup/x/refs/backup/lane/cli\n", [], None, False, "mirror", id="v55_tail_matches_ignored"),
        pytest.param(V55, 0, "abc123\trefs/backup/x/refs/heads/lane/cli\ndef456\trefs/backup/lane/cli\n", ["mirror has a backup of lane/cli at refs/backup/lane/cli; delete it with: git push mirror --delete refs/backup/lane/cli"], None, False, "mirror", id="v55_ignores_noise_among_exact_refs"),
        *[pytest.param(manifest, 0, stdout, warnings,
                       [("test-repo", "ls-remote", "mirror", "refs/heads/lane/cli", "refs/backup/lane/cli")],
                       True, "mirror", id=f"v54_{case}-{name}")
          for name, manifest in zip(["absent", "missing", "false", "string"], V54)
          for case, stdout, warnings in [
              ("exact_git_call", "", []),
              ("backup_only", "abc123\trefs/backup/lane/cli\n",
               ["mirror has a backup of lane/cli at refs/backup/lane/cli; delete it with: git push mirror --delete refs/backup/lane/cli"]),
          ]],
    ],
)
def test_remote_backup_warning(runtime_session, git_calls, manifest, returncode, stdout, expected_warnings, expected_calls, check_return, remote):
    git_calls.returncode = returncode
    git_calls.stdout = stdout
    result = runtime_session.remote_backup_warning(SimpleNamespace(repo="test-repo", m=manifest, mirror_remote=remote or "none", heads_remote=remote, local_only=not remote),"test-repo", "lane/cli")
    if check_return:
        assert result is None
    if expected_calls is not None:
        lookups = [("test-repo", "remote", "get-url", name) for name in (remote, "origin", remote)] if remote else []
        assert git_calls.calls == lookups + expected_calls
    assert git_calls.output.getvalue().splitlines() == ["  WARN: " + warning for warning in expected_warnings]
    assert "tok3n" not in git_calls.output.getvalue()
