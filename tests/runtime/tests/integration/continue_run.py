"""The continue_run fixture: codeteam-continue's main() over one fake team and herdr agent; conftest.py registers it."""
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.clock import FakeClock


@pytest.fixture
def continue_run(tmp_path, monkeypatch):
    """run(record, identity, identity_error=False, has_session=True): codeteam-continue's main() once, over one team
    "t1" whose session "lane" has state `record` (None as its session when has_session is false), and one herdr agent
    "t1-lane", idle, with "Connection lost mid-response" last on its screen; herdr's agent_identity returns `identity`
    or, with identity_error, raises. Returns (the herdr Mock, the continue state as read back, the log text)."""
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.setattr(sys, "path", list(sys.path))
    loader = importlib.machinery.SourceFileLoader(
        "codeteam_continue", str(Path(__file__).resolve().parents[4] / "bin" / "codeteam-continue")
    )
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    monkeypatch.setattr(module, "HOME", tmp_path)
    monkeypatch.setattr(module, "STATE", tmp_path / "run" / "continue-state.json")
    monkeypatch.setattr(module, "LOG", tmp_path / "scratchpad" / "continue.log")
    (tmp_path / "teams").mkdir()
    (tmp_path / "teams" / "t1.toml").write_text(
        f'product = "t1"\nworktree_root = "{tmp_path / "root"}"\n'
    )
    team_dir = tmp_path / "root" / "team"
    team_dir.mkdir(parents=True)
    herdr = Mock()
    herdr.agents.return_value = [{"name": "t1-lane", "agent_status": "idle", "completion_seq": 1}]
    herdr.agent_screen.return_value = (
        "API Error: Connection lost mid-response. The response above may be incomplete.\n"
        "────────────────────────────────────────\n❯ \n────────────────────────────────────────\n"
    )
    monkeypatch.setattr(module, "Herdr", lambda session: herdr)

    def run(record, identity, identity_error=False, has_session=True):
        session = SimpleNamespace(key="lane", display="t1-lane", agent="t1-lane") if has_session else None
        team = SimpleNamespace(product="t1", dir=team_dir, ports=SimpleNamespace(clock=FakeClock()),
                               session=lambda name: session,
                               load_state=lambda: {"lane": record})
        monkeypatch.setattr(module, "Team", lambda manifest: team, raising=False)
        herdr.agent_identity.return_value = identity
        if identity_error:
            herdr.agent_identity.side_effect = module.HerdrError("identity-error", "identity unavailable")
        module.main()
        state = json.loads(module.STATE.read_text()) if module.STATE.exists() else {}
        log = module.LOG.read_text() if module.LOG.exists() else ""
        return herdr, state, log
    return run
