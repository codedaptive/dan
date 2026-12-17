# codechi:test zut
from pathlib import Path

from dan.paths.context_state import context_state_path


def test_context_state_path():
    assert context_state_path("/lane/repo", None, None, "a") == Path("/lane/ledger/ctx-state.json")
    assert context_state_path("", "/tool", "/teams/sample.toml", "orc") == Path("/tool/run/ctx/sample-orc.json")
