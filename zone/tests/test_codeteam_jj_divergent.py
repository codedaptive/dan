"""Tests for the exported divergent-change error and the parse of where a squash sits."""

from types import SimpleNamespace

import pytest


# The parse of a squash's place is tested on the piece itself: pure code, no jj run, a ZUT (rule 11). The piece is
# loaded alone with a stand-in host.
class _JjError(Exception):
    pass


def _divergent(*commits, safe=None):
    return SimpleNamespace(commits=commits, safe=safe)


@pytest.mark.parametrize("output,retry,approved,expected", [
    pytest.param("", "squash", None, ("gone", None), id="gone"),
    pytest.param("a1 published\n", "squash", None, ("published", "a1"), id="published"),
    pytest.param("b2 current\n", "squash", None, ("current", "b2"), id="current"),
    pytest.param("c3 behind\n", "squash", None, ("behind", "c3"), id="behind"),
    pytest.param("only-one-field\n", "squash", None, _JjError, id="one-field"),
    pytest.param("a current extra\n", "squash", None, _JjError, id="three-fields"),
    pytest.param("a unknown\n", "squash", None, _JjError, id="unknown-placement"),
    pytest.param("COMMIT1 current\nCOMMIT2 behind\n", "squash-withdraw", None, _divergent("COMMIT1", "COMMIT2"),
                 id="divergent-withdraw"),
    pytest.param("COMMIT1 current\nCOMMIT2 behind\n", "squash", None, _divergent("COMMIT1", "COMMIT2"),
                 id="none-published-waits"),
    pytest.param("MAIN1 published\nZONE1 current\n", "squash", None, _divergent("MAIN1", "ZONE1"),
                 id="published-no-approval"),
    pytest.param("ZONE1 behind\nMAIN1 published\n", "squash", None, _divergent("ZONE1", "MAIN1"),
                 id="published-listed-second"),
    pytest.param("ZONE1 behind\nMAIN1 published\n", "squash", "MAIN1", _divergent("ZONE1", "MAIN1", safe="ZONE1"),
                 id="published-listed-second-approved"),
    pytest.param("MAIN1 published\nZONE1 current\n", "squash", "MAIN1", _divergent("MAIN1", "ZONE1", safe="ZONE1"),
                 id="published-is-approved"),
    pytest.param("MAIN1 published\nZONE1 current\n", "squash", "ZONE1", _divergent("MAIN1", "ZONE1"),
                 id="approved-is-zone-copy"),
    pytest.param("MAIN1 published\nZONE1 current\nZONE2 behind\n", "squash", None,
                 _divergent("MAIN1", "ZONE1", "ZONE2"), id="three-copies"),
    pytest.param("MAIN1 published\nMAIN2 published\n", "squash", None, _divergent("MAIN1", "MAIN2"),
                 id="two-published"),
])
def test_squash_place(load_share, output, retry, approved, expected):
    divergent = load_share("codeteam_jj_divergent.py", SimpleNamespace(
        JjError=_JjError, _log=None, _refuse_open_folders=None, _LIST_COMMITS='commit_id ++ "\\n"'))
    if expected is _JjError:
        with pytest.raises(_JjError) as caught:
            divergent._squash_place("nxrrlxty", output, retry, approved=approved)
        assert not isinstance(caught.value, divergent.Divergent)
    elif isinstance(expected, tuple):
        assert divergent._squash_place("nxrrlxty", output, retry, approved=approved) == expected
    else:
        with pytest.raises(divergent.Divergent) as caught:
            divergent._squash_place("nxrrlxty", output, retry, approved=approved)
        error = caught.value
        assert isinstance(error, _JjError)
        assert (error.change_id, error.commits, error.retry, error.safe) == (
            "nxrrlxty", expected.commits, retry, expected.safe)
        verb = "codeteam-land <manifest> drop-zone-copy <zone> nxrrlxty"
        said = (f"{expected.safe} is the zone's copy", verb) if expected.safe else ("wait",)
        assert all(token in str(error) for token in ("nxrrlxty", *expected.commits, *said, f"run {retry} again"))
        assert expected.safe or "drop-zone-copy" not in str(error)
        assert "jj abandon" not in str(error)
