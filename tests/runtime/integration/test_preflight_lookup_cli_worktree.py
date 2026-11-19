"""preflight_lookup_cli's worktree resolution; a ZIT because it changes into tmp_path for real."""
import pytest


@pytest.fixture
def module(preflight_lookup_cli_module):
    return preflight_lookup_cli_module


def test_worktree_is_resolved_from_current_directory(module, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)

    module.preflight_lookup_cli(".", ["one.py"])

    assert module.host.preflight_lookup.call_args.args[0] == str(tmp_path.resolve())
