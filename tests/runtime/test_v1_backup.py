# codechi:test zit
from dan.model.process import Result
from types import SimpleNamespace

import pytest

FLOWS = [{"land": {"v55": True}}, {}]


@pytest.fixture
def git_calls(runtime_session, monkeypatch):
    state = SimpleNamespace(calls=[], warnings=[], remote_returncode=0, push_returncode=0)

    def fake(request):
        _, _, repo, *args = request.argv
        args = tuple(args)
        state.calls.append((repo, *args))
        if args == ("remote", "get-url", "origin"):
            return 0, Result(state.remote_returncode)
        return 0, Result(state.push_returncode, stderr=b"boom")

    runtime_session.ports.proc.programs["git"] = fake
    monkeypatch.setattr(runtime_session, "warn", state.warnings.append)
    return state


def team(manifest, backup=True):
    return SimpleNamespace(repo="test-repo", base="main", backup=backup, m=manifest)


def test_v1_backup_v55_pushes_to_backup_refs_in_order(runtime_session, git_calls):
    runtime_session.backup(team({"land": {"v55": True}}), "lane/cli", "integration")

    assert git_calls.calls == [
        ("test-repo", "remote", "get-url", "origin"),
        ("test-repo", "push", "-q", "--force", "origin", "refs/heads/lane/cli:refs/backup/lane/cli"),
        ("test-repo", "push", "-q", "--force", "origin", "refs/heads/integration:refs/backup/integration"),
    ]


@pytest.mark.parametrize("manifest", [{}, {"land": {}}, {"land": {"v55": False}}, {"land": {"v55": "true"}}],
                         ids=["absent", "missing", "false", "string"])
def test_v1_backup_v54_pushes_to_heads_in_order(runtime_session, git_calls, manifest):
    runtime_session.backup(team(manifest), "lane/cli", "integration")

    assert git_calls.calls == [
        ("test-repo", "remote", "get-url", "origin"),
        ("test-repo", "push", "-q", "--force", "origin", "refs/heads/lane/cli:refs/heads/lane/cli"),
        ("test-repo", "push", "-q", "--force", "origin", "refs/heads/integration:refs/heads/integration"),
    ]


@pytest.mark.parametrize("manifest", FLOWS, ids=["v55", "v54"])
def test_v1_backup_never_pushes_base(runtime_session, git_calls, manifest):
    runtime_session.backup(team(manifest), "main")

    assert git_calls.calls == [("test-repo", "remote", "get-url", "origin")]


@pytest.mark.parametrize("manifest", FLOWS, ids=["v55", "v54"])
def test_v1_backup_disabled_makes_no_git_calls(runtime_session, git_calls, manifest):
    runtime_session.backup(team(manifest, backup=False), "lane/cli")

    assert git_calls.calls == []


@pytest.mark.parametrize("manifest", FLOWS, ids=["v55", "v54"])
def test_v1_backup_missing_origin_does_not_push(runtime_session, git_calls, manifest):
    git_calls.remote_returncode = 1
    runtime_session.backup(team(manifest), "lane/cli")

    assert git_calls.calls == [("test-repo", "remote", "get-url", "origin")]


@pytest.mark.parametrize("manifest", FLOWS, ids=["v55", "v54"])
def test_v1_backup_failed_push_warns(runtime_session, git_calls, manifest):
    git_calls.push_returncode = 1
    runtime_session.backup(team(manifest), "lane/cli")

    assert git_calls.warnings == ["backup push of lane/cli failed: boom"]
