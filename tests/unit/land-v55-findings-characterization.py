"""Characterize v5.4 findings before the v5.5 split."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_findings_characterization", str(ROOT / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_v54_findings_text_and_json(tmp_path, monkeypatch, capsys):
    items = [
        {"id": "feat#1", "state": "open", "severity": 2, "kind": "spec", "zone": "app", "wos": ["W1", "W2"], "by": "A", "also": ["B"], "where": "a.py:3", "what": "broken", "fixed_by": None},
        {"id": "feat#2", "state": "closed", "severity": 1, "kind": "test", "zone": "app", "wos": ["W3"], "by": "C", "also": [], "where": "b.py:4", "what": "missing", "fixed_by": "fix"},
    ]
    monkeypatch.setattr(cl, "load_findings", lambda team, key: items)
    team = SimpleNamespace(v55=False, dir=tmp_path)
    args = SimpleNamespace(feature="feat", open=False, zone=None, json=False)
    cl.cmd_findings(team, args)
    assert capsys.readouterr().out == ("feat#1  open  sev 2 spec  zone app  wos W1,W2  by A+B  a.py:3: broken\n"
                                       "feat#2  closed  sev 1 test  zone app  wos W3  by C  b.py:4: missing  fixed by fix\n")
    args.json = True
    cl.cmd_findings(team, args)
    assert json.loads(capsys.readouterr().out) == items


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
