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


@pytest.mark.parametrize("config, paths, expected", [
    pytest.param({}, ["roles/zone.md", "docs/design/SPEC-x.md", "rules/global.md", "README.md",
                      "docs/guide.md", "bin/x.py", "rules/check.py"],
                 ["docs/design/SPEC-x.md", "rules/global.md"], id="defaults"),
    pytest.param({"code_read_docs": []}, ["roles/zone.md", "docs/design/SPEC-x.md", "rules/global.md", "README.md",
                                           "docs/guide.md", "bin/x.py", "rules/check.py"],
                 ["docs/design/SPEC-x.md", "rules/global.md"], id="empty-prefixes"),
    pytest.param({"code_read_docs": []}, ["rulesets/a.md", "docs/designs/a.md", "docs/design-notes.md", "rules.md"], [], id="whole-folders"),
    pytest.param({"code_read_docs": ["docs/design/"]}, ["docs/design/a.md", "rules/b.md"], ["rules/b.md"], id="code-read"),
    pytest.param({}, ["rules/b.md", "docs/design/a.md", "rules/b.md", "docs/design/a.md"], ["rules/b.md", "docs/design/a.md"], id="duplicates"),
    pytest.param({"code_read_docs": ["prompts/"], "docs_only_suffixes": [".txt"]},
                 ["roles/a.txt", "prompts/a.txt", "docs/design/a.md", "rules/b.txt"], ["rules/b.txt"], id="configured-suffix"),
])
def test_doc_fix_crew_docs(config, paths, expected):
    assert cl.doc_fix_crew_docs(team_with(config), paths) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
