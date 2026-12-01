"""Tests for the exported divergent-change error and the parse of where a squash sits."""

from types import SimpleNamespace

import pytest


def test_divergent_error_contract(load_share):
    jj = load_share("codeteam_jj.py")
    error = jj.Divergent("nxrrlxty", ["COMMIT1", "COMMIT2"])
    assert isinstance(error, jj.JjError)
    assert error.change_id == "nxrrlxty"
    assert error.commits == ("COMMIT1", "COMMIT2")
    assert error.retry == "squash"
    assert all(token in str(error) for token in
               ("nxrrlxty", "COMMIT1", "COMMIT2", "jj abandon <commit>", "run squash again"))


# The parse of a squash's place is tested on the piece itself: pure code, no jj run, a ZUT (rule 11). The piece is
# loaded alone with a stand-in host.
class _JjError(Exception):
    pass


@pytest.mark.parametrize("output,retry,expected", [
    pytest.param("", "squash", ("gone", None), id="gone"),
    pytest.param("a1 published\n", "squash", ("published", "a1"), id="published"),
    pytest.param("b2 current\n", "squash", ("current", "b2"), id="current"),
    pytest.param("c3 behind\n", "squash", ("behind", "c3"), id="behind"),
    pytest.param("only-one-field\n", "squash", _JjError, id="one-field"),
    pytest.param("a current extra\n", "squash", _JjError, id="three-fields"),
    pytest.param("a unknown\n", "squash", _JjError, id="unknown-placement"),
    pytest.param("COMMIT1 current\nCOMMIT2 behind\n", "squash-withdraw", ("COMMIT1", "COMMIT2"),
                 id="divergent-withdraw"),
])
def test_squash_place(load_share, output, retry, expected):
    divergent = load_share("codeteam_jj_divergent.py", SimpleNamespace(
        JjError=_JjError, _log=None, _refuse_open_folders=None, _LIST_COMMITS='commit_id ++ "\\n"'))
    if expected is _JjError:
        with pytest.raises(_JjError) as caught:
            divergent._squash_place("nxrrlxty", output, retry)
        assert not isinstance(caught.value, divergent.Divergent)
    elif expected[0] in ("gone", "published", "current", "behind"):
        assert divergent._squash_place("nxrrlxty", output, retry) == expected
    else:
        with pytest.raises(divergent.Divergent) as caught:
            divergent._squash_place("nxrrlxty", output, retry)
        assert (caught.value.change_id, caught.value.commits, caught.value.retry) == ("nxrrlxty", expected, retry)
        assert all(token in str(caught.value) for token in (*expected, "jj abandon <commit>", f"run {retry} again"))
