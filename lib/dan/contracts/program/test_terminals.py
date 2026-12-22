# codechi:test zit
import os
import tempfile

import pytest

from dan.contracts.program.status_agent import StatusAgent


@pytest.mark.parametrize("env", [{}, {"TMPDIR": "", "CODETEAM_SESSION": ""}], ids=["unset", "empty"])
def test_stand_in_fallbacks(tmp_path, monkeypatch, env):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    StatusAgent(env, lambda state, kind: None, lambda text: None).prompt("fallback prompt")
    assert [path.name for path in tmp_path.iterdir()] == [f"{os.getpid()}-prompt-1"]
    assert (tmp_path / f"{os.getpid()}-prompt-1").read_text(encoding="utf-8") == "fallback prompt"
