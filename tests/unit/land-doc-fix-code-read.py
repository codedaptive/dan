"""Doc-fix refuses code-read and crew documents while allowing ordinary documents."""
import importlib.machinery
import importlib.util
import subprocess
import sys

import pytest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


loader = importlib.machinery.SourceFileLoader(
    "cl_doc_fix_code_read", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land")
)
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def facts_for(monkeypatch, paths, config):
    team = SimpleNamespace(c=lambda key, default=None: config.get(key, default))
    rec = {"tree": "/scratch/tree", "branch": "work", "wo": "wo-example", "tip": "reviewed"}

    def git(tree, *args, **kwargs):
        if args[:2] == ("symbolic-ref", "-q"):
            return SimpleNamespace(stdout="refs/heads/work\n", returncode=0)
        if args[:2] == ("rev-parse", "-q"):
            return SimpleNamespace(stdout="", returncode=1)
        return SimpleNamespace(stdout="written\n", returncode=0)

    monkeypatch.setattr(cl, "git", git)
    monkeypatch.setattr(cl, "out", lambda *args: "reviewed")
    monkeypatch.setattr(cl, "diff_code_files", lambda *args: (paths, []))
    monkeypatch.setattr(cl, "diff_test_moves", lambda *args: ([], []))
    monkeypatch.setattr(cl, "outside_walls", lambda *args: [])
    return cl.doc_fix_facts(team, rec, {})[1]


@pytest.mark.parametrize("path", ["docs/design/SPEC-x.md", "rules/global.md"])
def test_default_crew_documents_are_not_code_findings(monkeypatch, path):
    facts = facts_for(monkeypatch, [path], {})
    assert facts["code"] == []
    assert facts["crew"] == [path]
    assert cl.doc_fix_refusal(facts) is None


def test_default_code_read_document_is_a_code_finding(monkeypatch):
    facts = facts_for(monkeypatch, ["roles/zone-v55.md"], {})
    assert facts["code"] == ["roles/zone-v55.md"]
    assert facts["crew"] == []
    refusal = cl.doc_fix_refusal(facts)
    assert refusal.startswith("wo-example: not comment- or doc-only")
    assert "roles/zone-v55.md" in refusal


@pytest.mark.parametrize("path", ["README.md", "docs/guide.md"])
def test_ordinary_documents_accepted(monkeypatch, path):
    facts = facts_for(monkeypatch, [path], {})
    assert facts["code"] == []
    assert cl.doc_fix_refusal(facts) is None


def test_configured_prefix_refused_and_default_prefix_accepted(monkeypatch):
    config = {"code_read_docs": ["prompts/"]}
    facts = facts_for(monkeypatch, ["prompts/a.md"], config)
    assert facts["code"] == ["prompts/a.md"]
    refusal = cl.doc_fix_refusal(facts)
    assert refusal.startswith("wo-example: not comment- or doc-only")
    assert "prompts/a.md" in refusal

    facts = facts_for(monkeypatch, ["roles/a.md"], config)
    assert facts["code"] == []
    assert cl.doc_fix_refusal(facts) is None


def test_crew_docs_follow_detected_code_after_test_moves(monkeypatch):
    paths = ["src/a.py", "tests/moved.py", "docs/design/SPEC-x.md", "roles/a.md", "rules/global.md"]
    facts_for(monkeypatch, paths, {})
    monkeypatch.setattr(cl, "diff_code_files", lambda *args: (paths, ["src/a.py", "tests/moved.py"]))
    monkeypatch.setattr(cl, "diff_test_moves", lambda *args: ([{"path": "tests/moved.py", "group": "integration"}], ["src/a.py"]))
    team = SimpleNamespace(c=lambda key, default=None: default)
    rec = {"tree": "/scratch/tree", "branch": "work", "wo": "wo-example", "tip": "reviewed"}
    facts = cl.doc_fix_facts(team, rec, {})[1]
    assert facts["code"] == ["src/a.py", "roles/a.md"]
    assert facts["crew"] == ["docs/design/SPEC-x.md", "rules/global.md"]


@pytest.mark.parametrize(
    ("attributes", "expected"),
    [({"v55": True}, True), ({}, False), ({"v55": False}, False), ({"v55": 1}, False)],
    ids=["v55", "missing", "false", "truthy-non-bool"],
)
def test_doc_fix_facts_reports_v55_only_for_true(monkeypatch, attributes, expected):
    facts_for(monkeypatch, [], {})
    team = SimpleNamespace(c=lambda key, default=None: default, **attributes)
    rec = {"tree": "/scratch/tree", "branch": "work", "wo": "wo-example", "tip": "reviewed"}
    facts = cl.doc_fix_facts(team, rec, {})[1]
    assert facts.get("v55") is expected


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
