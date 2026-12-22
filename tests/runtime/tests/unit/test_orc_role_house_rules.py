# codechi:test zut
from pathlib import Path

import pytest


RELEASE = (
    "Write the version's list when you set up its branch. Afterwards add only fixes to listed changes. "
    "Record everything else on the next version's list. Ship when the list is done; move a late item rather than wait. "
    "Cut a fault that blocks another team as one commit on develop, outside the version, and see it through install "
    "and the blocked team's retry."
)
BOOTSTRAP = (
    "If a step fails the same way without your fix, and your fix is to the tool that runs it (or to the tool "
    "stopping it), don't wait. Go back to the last working version if that's quick; otherwise do that one step by "
    "hand, with hand evidence, one commit, one fault. Put back anything you moved. Write the moot note straight "
    "after. Once the fix is installed, rerun the skipped step through the tool. If you needed the same hand step "
    "before, put the cause on your next list."
)


@pytest.mark.parametrize("needle", [RELEASE, BOOTSTRAP, "docs/hand-recipes.md"], ids=["release", "bootstrap", "recipes"])
def test_orchestrator_house_rules(needle):
    text = " ".join((Path(__file__).resolve().parents[4] / "roles/orchestrator.md").read_text().split())
    assert " ".join(needle.split()) in text
    if needle == BOOTSTRAP:
        assert RELEASE in text and text.index(RELEASE) < text.index(BOOTSTRAP)
