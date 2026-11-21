"""Refusal text for crew documents directs fix-forward once landed (v5.4) or after publication (v5.5)."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest


loader = importlib.machinery.SourceFileLoader(
    "cl_doc_fix_crew_refusal", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land")
)
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.mark.parametrize("facts", [{"wo": "wo-example"}, {"wo": "wo-example", "crew": []}])
def test_no_crew_documents_have_no_refusal(facts):
    assert cl.doc_fix_crew_refusal(facts) is None


def test_crew_refusal_gives_fix_forward_instructions_and_lists_paths():
    facts = {"wo": "wo-example", "crew": ["docs/design/SPEC-x.md", "rules/global.md"], "v55": True}
    reason = cl.doc_fix_crew_refusal(facts)
    for token in ("wo-example", "SPEC v5.5:119", "`finding`", "docs/design/SPEC-x.md", "rules/global.md"):
        assert token in reason


@pytest.mark.parametrize("version", [{}, {"v55": False}], ids=["missing", "false"])
def test_v54_crew_refusal_gives_fix_forward_after_landing(version):
    facts = {"wo": "wo-example", "crew": ["docs/design/SPEC-x.md"], **version}
    reason = cl.doc_fix_crew_refusal(facts)
    for token in ("wo-example", "SPEC v5.4:61", "`finding`", "docs/design/SPEC-x.md"):
        assert token in reason


def test_crew_refusal_names_all_uncommitted_files_and_retry_instructions():
    facts = {
        "wo": "wo-example",
        "crew": ["docs/design/SPEC-x.md", "rules/global.md"],
        "changed": [
            "zone/docs/INTERFACE.md",
            "docs/design/SPEC-x.md",
            "MANUAL-zones.md",
            "rules/global.md",
        ],
    }
    reason = cl.doc_fix_crew_refusal(facts)
    assert reason is not None
    assert "\n  zone/docs/INTERFACE.md" in reason
    assert "\n  MANUAL-zones.md" in reason
    paths = ["docs/design/SPEC-x.md", "rules/global.md", "zone/docs/INTERFACE.md", "MANUAL-zones.md"]
    positions = [reason.rindex(path) for path in paths]
    assert positions == sorted(positions)
    assert "doc-fix" in reason


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
