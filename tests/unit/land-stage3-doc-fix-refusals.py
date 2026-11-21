"""stage3_request tells the reviewer what to do with each kind of doc-fix refusal (Orc #6607 on designer #6605): a
refused code-read document (roles/) is a code finding that sends the work order back; a refused spec or rule document
(docs/design/, rules/) is reverted so doc-fix can be retried, and filed as a fix-forward for the file's owner with
`finding` once the work order has landed."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_stage3_doc_fix_refusals",
                                              str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def text():
    team = SimpleNamespace(repo=Path("/fake"), landing="landing", manifest="team.toml")
    with patch.object(cl, "landed_refs", return_value=[]):
        return cl.stage3_request(team, [])


@pytest.mark.parametrize("included,excluded", [
    pytest.param(["docs/design/", "rules/", "revert it in the tree", "run doc-fix again for the rest",
                  "fix-forward for the file's owner", "filed with `finding` once the work order has landed",
                  "doc-fix refuses it too, but not as code, and it holds nothing"],
                 ["after the work order is published"], id="spec-and-rules"),
    pytest.param(["roles/", "filed as a finding", "sends the work order back"], [], id="code-and-roles"),
])
def test_stage3_request(text, included, excluded):
    for token in included:
        assert token in text
    for token in excluded:
        assert token not in text


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
