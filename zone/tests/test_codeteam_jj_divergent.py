"""Tests for the exported divergent-change error."""

from types import SimpleNamespace

import pytest


# Divergent is pure code, a ZUT (rule 11): the piece is loaded alone with a stand-in host.
class _JjError(Exception):
    pass


@pytest.mark.parametrize("commits,retry,safe", [
    pytest.param(("COMMIT1", "COMMIT2"), "squash-withdraw", None, id="none-safe-withdraw"),
    pytest.param(("COMMIT1", "COMMIT2"), "squash", None, id="none-safe-waits"),
    pytest.param(("ZONE1", "MAIN1"), "squash", "ZONE1", id="safe-listed-first"),
    pytest.param(("MAIN1", "ZONE1"), "squash", "ZONE1", id="safe-listed-second"),
    pytest.param(("MAIN1", "ZONE1", "ZONE2"), "squash", None, id="three-copies"),
])
def test_divergent(load_share, commits, retry, safe):
    divergent = load_share("codeteam_jj_divergent.py", SimpleNamespace(JjError=_JjError))
    error = divergent.Divergent("nxrrlxty", list(commits), retry, safe=safe)
    assert isinstance(error, _JjError)
    assert (error.change_id, error.commits, error.retry, error.safe) == ("nxrrlxty", commits, retry, safe)
    verb = "codeteam-land <manifest> drop-zone-copy <zone> nxrrlxty"
    said = (f"{safe} is the zone's copy", verb) if safe else ("wait",)
    assert all(token in str(error) for token in ("nxrrlxty", *commits, *said, f"run {retry} again"))
    assert safe or "drop-zone-copy" not in str(error)
    assert "jj abandon" not in str(error)
