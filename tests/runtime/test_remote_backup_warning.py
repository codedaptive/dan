import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
V55 = {"land": {"v55": True}}
V54 = [{}, {"land": {}}, {"land": {"v55": False}}, {"land": {"v55": "true"}}]


@pytest.fixture(scope="module")
def codeteam():
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in (
            "CT_COMPACT_HOURS",
            "CT_EXIT_HOURS",
            "CT_SWAP_IDLE_MIN",
            "CT_API_RESUME_PER_RUN",
        ):
            os.environ.pop(name, None)
        loader = importlib.machinery.SourceFileLoader("codeteam", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
        os.environ.clear()
        os.environ.update(environment)


@pytest.fixture
def git_calls(codeteam, monkeypatch):
    state = SimpleNamespace(calls=[], warnings=[], returncode=0, stdout="")

    def fake(repo, *args, check=True):
        state.calls.append((repo, *args, check))
        return SimpleNamespace(returncode=state.returncode, stdout=state.stdout, stderr="")

    monkeypatch.setattr(codeteam, "git", fake)
    monkeypatch.setattr(codeteam, "warn", state.warnings.append)
    return state


@pytest.mark.parametrize(
    "manifest,returncode,stdout,tokens,expected_calls,check_return",
    [
        pytest.param(V55, 0, "", [], [("test-repo", "ls-remote", "origin", "refs/heads/lane/cli", "refs/backup/lane/cli", False)], True, id="v55_exact_git_call"),
        pytest.param(V55, 0, "abc123\trefs/backup/lane/cli\n", ["git push origin --delete refs/backup/lane/cli"], None, False, id="v55_backup_only"),
        pytest.param(V55, 0, "abc123\trefs/heads/lane/cli\n", ["refs/heads/lane/cli"], None, False, id="v55_head_only"),
        pytest.param(V55, 2, "", [], None, False, id="v55_neither_on_error"),
        pytest.param(V55, 0, "", [], None, False, id="v55_empty_success"),
        pytest.param(V55, 2, "abc123\trefs/backup/lane/cli\n", [], None, False, id="v55_error_with_matching_output"),
        pytest.param(V55, 0, "abc123\trefs/backup/lane/cli\ndef456\trefs/heads/lane/cli\n", ["refs/heads/lane/cli, refs/backup/lane/cli", "git push origin --delete refs/backup/lane/cli"], None, False, id="v55_both_in_canonical_order"),
        pytest.param(V55, 0, "abc123\trefs/backup/x/refs/heads/lane/cli\ndef456\trefs/backup/x/refs/backup/lane/cli\n", [], None, False, id="v55_tail_matches_ignored"),
        pytest.param(V55, 0, "abc123\trefs/backup/x/refs/heads/lane/cli\ndef456\trefs/backup/lane/cli\n", ["git push origin --delete refs/backup/lane/cli"], None, False, id="v55_ignores_noise_among_exact_refs"),
        *[pytest.param(manifest, rc, "", tokens, [("test-repo", "ls-remote", "--exit-code", "--heads", "origin", "lane/cli", False)], False, id=f"v54_{case}-{name}") for name, manifest in zip(["absent", "missing", "false", "string"], V54) for case, rc, tokens in [("exact_git_call_and_warning", 0, ["lane/cli"]), ("nonzero_does_not_warn", 2, [])]],
    ],
)
def test_remote_backup_warning(codeteam, git_calls, manifest, returncode, stdout, tokens, expected_calls, check_return):
    git_calls.returncode = returncode
    git_calls.stdout = stdout
    result = codeteam.remote_backup_warning(SimpleNamespace(repo="test-repo", m=manifest), "test-repo", "lane/cli")
    if check_return:
        assert result is None
    if expected_calls is not None:
        assert git_calls.calls == expected_calls
    assert len(git_calls.warnings) == bool(tokens)
    if tokens:
        assert all(token in git_calls.warnings[0] for token in tokens)
