#!/opt/homebrew/bin/python3 -u
"""Stage 3: a work order whose reviewer findings were all dropped lands with no new commit; one with a finding
still open is refused until something is committed (Orc-Tessera #3816, Orc-Aimodel #3813). Git and findings are
faked; nothing touches a repo."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_dropped", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", stderr="", returncode=0)):
    loader.exec_module(cl)

REC = {"wo": "w1", "tip": "t" * 40}
PREVIOUS = {"reviewers": {"Kong": "findings"}, "seen": {"Kong": ["t" * 40]}}


def finding(state, by="Kong", wo="w1", fid="f#1"):
    return {"id": fid, "state": state, "by": by, "also": [], "wos": [wo]}


@pytest.mark.parametrize("findings,new,previous,expected", [
    pytest.param([finding("dropped"), finding("dropped", fid="f#2")], [[]], PREVIOUS, {}, id="all-dropped"),
    pytest.param([finding("dropped"), finding("open", fid="f#2")], [[]], PREVIOUS, None, id="open"),
    pytest.param([finding("dropped"), finding("open", by="Perkins", fid="p#1")], [[]], PREVIOUS, None, id="other-reviewer"),
    pytest.param([finding("dropped"), finding("open", wo="w2", fid="f#9")], [[]], PREVIOUS, {}, id="other-order"),
    pytest.param([finding("open")], [["n" * 40]], PREVIOUS, {"Kong": ["n" * 40]}, id="new-commit"),
    pytest.param([finding("open")], [[], ["c" * 40]], dict(PREVIOUS, tip="o" * 40),
                 {"Kong": ["c" * 40]}, id="merge-only"),
    pytest.param([finding("open")], [[]], dict(PREVIOUS, tip=REC["tip"]), None, id="same-tip"),
])
def test_reviewer_ranges(findings, new, previous, expected):
    with patch.object(cl, "review_range", side_effect=new), \
            patch.object(cl, "all_findings", return_value=findings):
        if expected is None:
            with pytest.raises(SystemExit):
                cl.reviewer_ranges(SimpleNamespace(), REC, previous, ["Kong"])
        else:
            assert cl.reviewer_ranges(SimpleNamespace(), REC, previous, ["Kong"]) == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
