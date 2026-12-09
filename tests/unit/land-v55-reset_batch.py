"""Batch reset: under jj each merge peeled newest first; under ccwuji one back-out of the whole batch."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_reset_batch", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("history,origin,onto,position", [
    # jj: each predecessor newest first, then the base, each onto its change's visible commit.
    pytest.param("jj", None, ["VP2", "VP1", "VBASE"], "at-VBASE", id="jj-peels-each-merge"),
    # ccwuji: the whole batch goes in one back-out (SPEC v5.5 §11, To the base), onto the commit as recorded.
    pytest.param("ccwuji", None, ["BASE"], "at-BASE", id="ccwuji-one-back-out-to-base"),
    pytest.param("ccwuji", "ORIGIN", ["ORIGIN"], "at-ORIGIN", id="ccwuji-one-back-out-to-origin"),
])
def test_batch_resets_back_to_base(monkeypatch, tmp_path, history, origin, onto, position):
    team = SimpleNamespace(integration="integration", dir=tmp_path)
    (tmp_path / cl.LANDING_FILE).write_text("{}")
    folder, cfg = Path("/integration"), Path("/config")
    rec = {"base": "BASE", "batch": [{"position": "P1"}, {"position": "P2"}, {"position": "P3"}]}
    reset = Mock(side_effect=lambda folder, integration, origin, config: f"at-{origin}")
    jj = SimpleNamespace(history=lambda: history, reset_integration=reset,
                         current_commit=lambda tree, commit, config: ("change", "V" + commit))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    record = Mock()
    monkeypatch.setattr(cl, "record_positions", record)
    assert cl.reset_batch(team, rec, folder, cfg, origin, step="custom-step") == position
    assert [c.args[2] for c in reset.call_args_list] == onto
    record.assert_called_once_with(team, {"refs/heads/integration": position}, "custom-step")
    assert not (tmp_path / cl.LANDING_FILE).exists()


def test_single_record_uses_existing_reset(monkeypatch):
    team, rec, folder, cfg = object(), {"change_id": "A"}, Path("/integration"), Path("/config")
    reset = Mock(return_value="BASE")
    monkeypatch.setattr(cl, "reset_landing", reset)
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(reset_integration=Mock()))
    assert cl.reset_batch(team, rec, folder, cfg) == "BASE"
    reset.assert_called_once_with(team, rec, folder, cfg, None, "land-verdict")
    cl.codeteam_jj.reset_integration.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
