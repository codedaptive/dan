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


@pytest.mark.parametrize("config, paths, expected", [
    pytest.param({}, ["roles/z.md", "docs/design/SPEC.md", "roles/render.py", "README.md", "roles/a.md"],
                 ["roles/z.md", "roles/a.md"], id="defaults"),
    pytest.param({"code_read_docs": ["prompts/"]}, ["roles/a.md", "prompts/a.md"], ["prompts/a.md"], id="prefix"),
    pytest.param({"code_read_docs": []}, ["roles/a.md"], [], id="empty-prefix"),
    pytest.param({"docs_only_suffixes": [".txt"]}, ["roles/a.md", "roles/a.txt"], ["roles/a.txt"], id="suffix"),
])
def test_code_read_docs(config, paths, expected):
    assert cl.code_read_docs(team_with(config), paths) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
