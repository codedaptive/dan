from types import SimpleNamespace

import pytest


FLOWS = [{"land": {"v55": True}}, {}]


@pytest.fixture
def git_calls(runtime_codeteam, monkeypatch):
    state = SimpleNamespace(calls=[], warnings=[], remote_returncode=0, push_returncode=0)

    def fake(repo, *args, check=True):
        state.calls.append((repo, *args, check))
        if args == ("remote", "get-url", "origin"):
            return SimpleNamespace(returncode=state.remote_returncode, stderr="")
        return SimpleNamespace(returncode=state.push_returncode, stderr="boom")

    monkeypatch.setattr(runtime_codeteam, "git", fake)
    monkeypatch.setattr(runtime_codeteam, "warn", state.warnings.append)
    return state


def team(manifest, backup=True):
    return SimpleNamespace(repo="test-repo", base="main", backup=backup, m=manifest)


def test_v1_backup_v55_pushes_to_backup_refs_in_order(runtime_codeteam, git_calls):
    runtime_codeteam.backup(team({"land": {"v55": True}}), "lane/cli", "integration")

    assert git_calls.calls == [
        ("test-repo", "remote", "get-url", "origin", False),
        ("test-repo", "push", "-q", "--force", "origin", "refs/heads/lane/cli:refs/backup/lane/cli", False),
        ("test-repo", "push", "-q", "--force", "origin", "refs/heads/integration:refs/backup/integration", False),
    ]


@pytest.mark.parametrize("manifest", [{}, {"land": {}}, {"land": {"v55": False}}, {"land": {"v55": "true"}}],
                         ids=["absent", "missing", "false", "string"])
def test_v1_backup_v54_pushes_to_heads_in_order(runtime_codeteam, git_calls, manifest):
    runtime_codeteam.backup(team(manifest), "lane/cli", "integration")

    assert git_calls.calls == [
        ("test-repo", "remote", "get-url", "origin", False),
        ("test-repo", "push", "-q", "--force", "origin", "refs/heads/lane/cli:refs/heads/lane/cli", False),
        ("test-repo", "push", "-q", "--force", "origin", "refs/heads/integration:refs/heads/integration", False),
    ]


@pytest.mark.parametrize("manifest", FLOWS, ids=["v55", "v54"])
def test_v1_backup_never_pushes_base(runtime_codeteam, git_calls, manifest):
    runtime_codeteam.backup(team(manifest), "main")

    assert git_calls.calls == [("test-repo", "remote", "get-url", "origin", False)]


@pytest.mark.parametrize("manifest", FLOWS, ids=["v55", "v54"])
def test_v1_backup_disabled_makes_no_git_calls(runtime_codeteam, git_calls, manifest):
    runtime_codeteam.backup(team(manifest, backup=False), "lane/cli")

    assert git_calls.calls == []


@pytest.mark.parametrize("manifest", FLOWS, ids=["v55", "v54"])
def test_v1_backup_missing_origin_does_not_push(runtime_codeteam, git_calls, manifest):
    git_calls.remote_returncode = 1
    runtime_codeteam.backup(team(manifest), "lane/cli")

    assert git_calls.calls == [("test-repo", "remote", "get-url", "origin", False)]


@pytest.mark.parametrize("manifest", FLOWS, ids=["v55", "v54"])
def test_v1_backup_failed_push_warns(runtime_codeteam, git_calls, manifest):
    git_calls.push_returncode = 1
    runtime_codeteam.backup(team(manifest), "lane/cli")

    assert git_calls.warnings == ["backup push of lane/cli failed: boom"]
