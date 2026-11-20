"""Code-read document classification at the landing boundary."""
import importlib.machinery
import importlib.util
import subprocess
import sys

import pytest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


loader = importlib.machinery.SourceFileLoader(
    "cl_code_read_docs", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land")
)
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def team_with(config):
    return SimpleNamespace(c=lambda key, default=None: config.get(key, default))


def test_default_prefix_and_suffix_preserve_order():
    paths = ["roles/z.md", "docs/design/SPEC.md", "roles/render.py", "README.md", "roles/a.md"]
    assert cl.code_read_docs(team_with({}), paths) == ["roles/z.md", "roles/a.md"]


def test_configured_prefix_replaces_default():
    assert cl.code_read_docs(team_with({"code_read_docs": ["prompts/"]}),
                             ["roles/a.md", "prompts/a.md"]) == ["prompts/a.md"]


def test_empty_prefix_list_disables_code_read_documents():
    assert cl.code_read_docs(team_with({"code_read_docs": []}), ["roles/a.md"]) == []


def test_configured_document_suffix_replaces_default():
    assert cl.code_read_docs(team_with({"docs_only_suffixes": [".txt"]}),
                             ["roles/a.md", "roles/a.txt"]) == ["roles/a.txt"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
