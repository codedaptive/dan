"""Rule 12 notification examples for the shared security router."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_security_router", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def team():
    return SimpleNamespace(manifest="team.toml", c=lambda key, default: "Skippy" if key == "orchestrator" else default, notify=Mock())


# What each reader acts on: the coordinator opens a fix-forward order and holds nothing; the orchestrator records it
# open and holds no work.
REQUEST_ACTION = ["FIX-FORWARD", "holds nothing"]
NOTE_ACTION = ["fix-forward", "holds no work"]


@pytest.mark.parametrize("finding, source, command, deliveries, tokens", [
    pytest.param({"id": "feat#1", "zone": "app", "where": "a.py:3", "severity": 2, "what": "leak", "by": "Perkins"},
                 "work orders W1", "codeteam-land team.toml land <wo> --fixes feat#1",
                 [("Coord-app", "REQUEST", REQUEST_ACTION), ("Skippy", "NOTE", NOTE_ACTION)],
                 ["feat#1", "app", "W1", "sev 2", "a.py:3", "leak", "Perkins"], id="app"),
    pytest.param({"id": "feat#2", "zone": "orc", "where": "b.py:7", "severity": 1, "what": "secret", "by": "Kong"},
                 "change abc at 123", "codeteam-land team.toml squash orc --fixes feat#2",
                 [("Skippy", "REQUEST", REQUEST_ACTION)], ["feat#2", "orc", "abc", "123", "sev 1", "b.py:7", "secret", "Kong"],
                 id="orc"),
])
def test_security_fix_forward_deliveries(finding, source, command, deliveries, tokens):
    t = team()
    cl.security_fix_forward(t, finding, source, command)
    calls = t.notify.call_args_list
    assert [(entry.args[0], entry.args[1]) for entry in calls] == [(to, kind) for to, kind, _ in deliveries]
    for entry, (_, _, action) in zip(calls, deliveries):
        for token in tokens + action:
            assert token in entry.args[2], token
    assert command in calls[0].args[2]
    assert f"codeteam-land team.toml finding-drop {finding['id']} --reason <why>" in calls[0].args[2]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
