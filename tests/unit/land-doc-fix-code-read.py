"""Doc-fix refuses code-read documents while allowing ordinary documents."""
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


def test_default_roles_refused_and_design_document_accepted(monkeypatch):
    facts = facts_for(monkeypatch, ["roles/zone-v55.md"], {})
    assert facts["code"] == ["roles/zone-v55.md"]
    refusal = cl.doc_fix_refusal(facts)
    assert refusal.startswith("wo-example: not comment- or doc-only")
    assert "roles/zone-v55.md" in refusal

    facts = facts_for(monkeypatch, ["docs/design/SPEC-x.md"], {})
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


def test_code_read_docs_follow_detected_code_after_test_moves(monkeypatch):
    facts_for(monkeypatch, ["src/a.py", "roles/a.md"], {})
    monkeypatch.setattr(cl, "diff_code_files", lambda *args: (["src/a.py", "roles/a.md"], ["src/a.py"]))
    monkeypatch.setattr(cl, "diff_test_moves", lambda *args: ([], ["src/a.py"]))
    team = SimpleNamespace(c=lambda key, default=None: default)
    rec = {"tree": "/scratch/tree", "branch": "work", "wo": "wo-example", "tip": "reviewed"}
    facts = cl.doc_fix_facts(team, rec, {})[1]
    assert facts["code"] == ["src/a.py", "roles/a.md"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
