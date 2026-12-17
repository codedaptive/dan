# codechi:test zit
from dan.model.process import Result
from types import SimpleNamespace

import pytest

V55 = {"land": {"v55": True}}
V54 = [{}, {"land": {}}, {"land": {"v55": False}}, {"land": {"v55": "true"}}]


@pytest.fixture
def git_calls(runtime_session, monkeypatch):
    state = SimpleNamespace(calls=[], warnings=[], returncode=0, stdout="")

    def fake(request):
        _, _, repo, *args = request.argv
        args = tuple(args)
        state.calls.append((repo, *args))
        return 0, Result(state.returncode, state.stdout.encode())

    runtime_session.ports.proc.programs["git"] = fake
    monkeypatch.setattr(runtime_session, "warn", state.warnings.append)
    return state


@pytest.mark.parametrize(
    "manifest,returncode,stdout,expected_warnings,expected_calls,check_return",
    [
        pytest.param(V55, 0, "", [], [("test-repo", "ls-remote", "origin", "refs/heads/lane/cli", "refs/backup/lane/cli")], True, id="v55_exact_git_call"),
        pytest.param(V55, 0, "abc123\trefs/backup/lane/cli\n", ["origin has a backup of lane/cli at refs/backup/lane/cli; delete it with: git push origin --delete refs/backup/lane/cli"], None, False, id="v55_backup_only"),
        pytest.param(V55, 0, "abc123\trefs/heads/lane/cli\n", ["origin has a backup of lane/cli at refs/heads/lane/cli; delete it on GitHub when you no longer want it"], None, False, id="v55_head_only"),
        pytest.param(V55, 2, "", [], None, False, id="v55_neither_on_error"),
        pytest.param(V55, 0, "", [], None, False, id="v55_empty_success"),
        pytest.param(V55, 2, "abc123\trefs/backup/lane/cli\n", [], None, False, id="v55_error_with_matching_output"),
        pytest.param(V55, 0, "abc123\trefs/backup/lane/cli\ndef456\trefs/heads/lane/cli\n", [
            "origin has a backup of lane/cli at refs/heads/lane/cli, refs/backup/lane/cli; "
            "delete refs/heads/lane/cli on GitHub when you no longer want it, and delete refs/backup/lane/cli "
            "with: git push origin --delete refs/backup/lane/cli"
        ], None, False, id="v55_both_in_canonical_order"),
        pytest.param(V55, 0, "abc123\trefs/backup/x/refs/heads/lane/cli\ndef456\trefs/backup/x/refs/backup/lane/cli\n", [], None, False, id="v55_tail_matches_ignored"),
        pytest.param(V55, 0, "abc123\trefs/backup/x/refs/heads/lane/cli\ndef456\trefs/backup/lane/cli\n", ["origin has a backup of lane/cli at refs/backup/lane/cli; delete it with: git push origin --delete refs/backup/lane/cli"], None, False, id="v55_ignores_noise_among_exact_refs"),
        *[pytest.param(manifest, rc, "", warnings, [("test-repo", "ls-remote", "--exit-code", "--heads", "origin", "lane/cli")], False, id=f"v54_{case}-{name}") for name, manifest in zip(["absent", "missing", "false", "string"], V54) for case, rc, warnings in [("exact_git_call_and_warning", 0, ["origin has a backup of lane/cli; delete it on GitHub when you no longer want it"]), ("nonzero_does_not_warn", 2, [])]],
    ],
)
def test_remote_backup_warning(runtime_session, git_calls, manifest, returncode, stdout, expected_warnings, expected_calls, check_return):
    git_calls.returncode = returncode
    git_calls.stdout = stdout
    result = runtime_session.remote_backup_warning(SimpleNamespace(repo="test-repo", m=manifest), "test-repo", "lane/cli")
    if check_return:
        assert result is None
    if expected_calls is not None:
        assert git_calls.calls == expected_calls
    assert git_calls.warnings == expected_warnings
