"""Doc-fix commit refusals: the reason printed and the order of its code and crew lists."""
import importlib.machinery
import importlib.util
import subprocess
import sys

import pytest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


loader = importlib.machinery.SourceFileLoader(
    "cl_doc_fix_code_read", str(Path(__file__).resolve().parents[3] / "bin/codeteam-land")
)
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.mark.parametrize(
    ("code", "expected"),
    [([], "does not go back"), (["src/a.py"], "not comment- or doc-only")],
    ids=["crew-only", "code-and-crew"],
)
def test_doc_fix_commit_refuses_with_correct_reason(monkeypatch, tmp_path, capsys, code, expected):
    rec = {"tree": str(tmp_path), "tip": "t", "branch": "b", "wo": "wo-example"}
    facts = {"wo": "wo-example", "branch": "b", "on_branch": True, "head": "t", "tip": "t",
             "changed": ["docs/design/SPEC-x.md", *code], "outside": [], "code": code,
             "crew": ["docs/design/SPEC-x.md"], "moves": [], "unit_moves": []}
    monkeypatch.setattr(cl, "doc_fix_facts", lambda *args: ("tree", facts))
    monkeypatch.setattr(cl, "out", lambda *args: "index")
    monkeypatch.setattr(cl, "git", lambda *args, **kwargs: None)
    with pytest.raises(SystemExit):
        cl.doc_fix_commit(SimpleNamespace(), rec, "msg")
    assert expected in capsys.readouterr().err


def test_doc_fix_commit_reports_code_before_crew_and_all_uncommitted(monkeypatch, tmp_path, capsys):
    rec = {"tree": str(tmp_path), "tip": "t", "branch": "b", "wo": "wo-example"}
    facts = {"wo": "wo-example", "branch": "b", "on_branch": True, "head": "t", "tip": "t",
             "changed": ["docs/design/SPEC-x.md", "src/a.py", "zone/docs/INTERFACE.md"],
             "outside": [], "code": ["src/a.py"], "crew": ["docs/design/SPEC-x.md"],
             "moves": [], "unit_moves": []}
    monkeypatch.setattr(cl, "doc_fix_facts", lambda *args: ("tree", facts))
    monkeypatch.setattr(cl, "out", lambda *args: "index")
    monkeypatch.setattr(cl, "git", lambda *args, **kwargs: None)
    with pytest.raises(SystemExit):
        cl.doc_fix_commit(SimpleNamespace(), rec, "msg")
    reason = capsys.readouterr().err
    code_text = "not comment- or doc-only (D412 reads these as code; file them as findings):\n  src/a.py"
    crew_text = "files left uncommitted:\n  docs/design/SPEC-x.md\n  src/a.py\n  zone/docs/INTERFACE.md"
    assert code_text in reason
    assert crew_text in reason
    assert reason.index(code_text) < reason.index(crew_text)
    assert "Kong: revert the spec or rule edits (never yours to fix) and run doc-fix again for the rest." in reason


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
