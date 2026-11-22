"""Characterize v5.4 findings before the v5.5 split."""
import importlib
import json
import sys
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_findings_characterization")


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
