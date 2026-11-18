"""Rule 12 notification examples for the shared security router."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_security_router", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def team():
    return SimpleNamespace(manifest="team.toml", c=lambda key, default: "Skippy" if key == "orchestrator" else default, notify=Mock())


def test_app_request_then_orchestrator_note():
    t = team()
    finding = {"id": "feat#1", "zone": "app", "where": "a.py:3", "severity": 2, "what": "leak", "by": "Perkins"}
    cl.security_fix_forward(t, finding, "work orders W1", "codeteam-land team.toml land <wo> --fixes feat#1")
    assert t.notify.call_args_list == [
        call("Coord-app", "REQUEST", "FIX-FORWARD feat#1 | zone app | work orders W1 | sev 2 security | a.py:3: leak | from Perkins. A security finding holds nothing (rule 12): open a fix-forward work order; it goes up with codeteam-land team.toml land <wo> --fixes feat#1. Not real: codeteam-land team.toml finding-drop feat#1 --reason <why>."),
        call("Skippy", "NOTE", "SECURITY feat#1 | zone app | work orders W1 | sev 2 | a.py:3: leak | from Perkins. Recorded open and sent to Coord-app as a fix-forward; it holds no work."),
    ]


def test_orc_request_only_uses_configured_orchestrator():
    t = team()
    finding = {"id": "feat#2", "zone": "orc", "where": "b.py:7", "severity": 1, "what": "secret", "by": "Kong"}
    cl.security_fix_forward(t, finding, "change abc at 123", "codeteam-land team.toml squash orc --fixes feat#2")
    assert t.notify.call_args_list == [call("Skippy", "REQUEST", "FIX-FORWARD feat#2 | zone orc | change abc at 123 | sev 1 security | b.py:7: secret | from Kong. A security finding holds nothing (rule 12): open a fix-forward work order; it goes up with codeteam-land team.toml squash orc --fixes feat#2. Not real: codeteam-land team.toml finding-drop feat#2 --reason <why>.")]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
