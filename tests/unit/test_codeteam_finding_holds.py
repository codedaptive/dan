"""finding_holds (share/codeteam_finding_holds.py; rule 12, D552): a security finding holds nothing, every other kind
holds as before."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_finding_holds import finding_holds  # noqa: E402


@pytest.mark.parametrize("finding,expected", [
    pytest.param({"id": "f#1", "kind": "security", "severity": 1}, False, id="security"),
    *[pytest.param({"id": "f#1", "kind": kind}, True, id=kind)
      for kind in ("spec", "architecture", "boundary", "layer", "test", "comment", "other")],
    pytest.param({"id": "f#1"}, True, id="no-kind"),
])
def test_finding_holds(finding, expected):
    assert finding_holds(finding) is expected
