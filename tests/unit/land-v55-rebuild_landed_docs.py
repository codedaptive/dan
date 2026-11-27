"""Fallback when the landed docs diff cannot be read."""
import importlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_rebuild_landed_docs")


@pytest.mark.parametrize("case", ["jj-error", "os-error", "restore-all"])
def test_docs_rebuild_fallback(monkeypatch, case):
    jj_error = cl.codeteam_jj.JjError
    error = {"jj-error": jj_error("diff failed"), "os-error": OSError("diff failed")}.get(case)
    jj = Mock(side_effect=error)
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(_jj=jj, history=lambda: "jj", JjError=jj_error))
    monkeypatch.setattr(cl, "git", Mock())
    monkeypatch.setattr(cl.subprocess, "run", Mock(return_value=SimpleNamespace(returncode=0)))
    monkeypatch.setattr(cl, "team_env", Mock(return_value={}))
    team = SimpleNamespace(v55=True, cfg={"docs": {"enabled": True, "after": "true"}})
    folder, cfg = Path("/integration"), Path("/config")
    if case == "restore-all":
        cl.drop_docs_rebuild({"docs_rebuilt": "all"}, folder, cfg)
        assert jj.call_args.args[0] == ["restore"]
    else:
        rec = {}
        cl.rebuild_landed_docs(team, rec, folder, cfg)
        assert rec.get("docs_rebuilt") == "all"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
