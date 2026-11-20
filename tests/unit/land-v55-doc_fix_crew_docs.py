"""Doc-fix classification of crew documents."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest


loader = importlib.machinery.SourceFileLoader(
    "cl_doc_fix_crew_docs", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land")
)
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def team_with(config):
    return SimpleNamespace(c=lambda key, default=None: config.get(key, default))


def test_defaults_select_crew_documents_in_input_order():
    paths = ["roles/zone.md", "docs/design/SPEC-x.md", "rules/global.md", "README.md",
             "docs/guide.md", "bin/x.py", "rules/check.py"]
    assert cl.doc_fix_crew_docs(team_with({}), paths) == [
        "docs/design/SPEC-x.md", "rules/global.md"
    ]


def test_empty_code_read_prefixes_keep_fixed_folders():
    paths = ["roles/zone.md", "docs/design/SPEC-x.md", "rules/global.md", "README.md",
             "docs/guide.md", "bin/x.py", "rules/check.py"]
    assert cl.doc_fix_crew_docs(team_with({"code_read_docs": []}), paths) == [
        "docs/design/SPEC-x.md", "rules/global.md"
    ]


def test_fixed_folders_match_whole_folder_names():
    paths = ["rulesets/a.md", "docs/designs/a.md", "docs/design-notes.md", "rules.md"]
    assert cl.doc_fix_crew_docs(team_with({"code_read_docs": []}), paths) == []


def test_code_read_documents_are_excluded_from_crew():
    paths = ["docs/design/a.md", "rules/b.md"]
    assert cl.doc_fix_crew_docs(team_with({"code_read_docs": ["docs/design/"]}), paths) == ["rules/b.md"]


def test_repeated_crew_paths_return_once_in_input_order():
    paths = ["rules/b.md", "docs/design/a.md", "rules/b.md", "docs/design/a.md"]
    assert cl.doc_fix_crew_docs(team_with({}), paths) == ["rules/b.md", "docs/design/a.md"]


def test_configured_suffix_applies_to_crew_documents():
    config = {"code_read_docs": ["prompts/"], "docs_only_suffixes": [".txt"]}
    paths = ["roles/a.txt", "prompts/a.txt", "docs/design/a.md", "rules/b.txt"]
    assert cl.doc_fix_crew_docs(team_with(config), paths) == ["rules/b.txt"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
