"""Tests for the exported divergent-change error and the parse of where a squash sits."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


SPEC = importlib.util.spec_from_file_location(
    "codeteam_jj_divergent_test", Path(__file__).resolve().parents[2] / "share" / "codeteam_jj.py"
)
jj = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(jj)


@pytest.mark.parametrize("change,options,retry", [
    pytest.param("nxrrlxty", {}, "squash", id="default"),
    pytest.param("ID", {"retry": "squash-withdraw"}, "squash-withdraw", id="withdraw"),
])
def test_divergent_error_contract(change, options, retry):
    error = jj.Divergent(change, ["COMMIT1", "COMMIT2"], **options)
    assert isinstance(error, jj.JjError)
    assert error.change_id == change
    assert error.commits == ("COMMIT1", "COMMIT2")
    assert error.retry == retry
    assert all(token in str(error) for token in
               (change, "COMMIT1", "COMMIT2", "jj abandon <commit>", f"run {retry} again"))


# The pure parse of a squash's place, tested directly on the piece (Orc #7944, rule 11: a ZUT tests the file's private
# helpers). The piece is loaded alone with a stand-in host, so no jj runs.
class _JjError(Exception):
    pass


_PIECE_SPEC = importlib.util.spec_from_file_location(
    "codeteam_jj_divergent_piece_test", Path(__file__).resolve().parents[2] / "share" / "codeteam_jj_divergent.py"
)
divergent = importlib.util.module_from_spec(_PIECE_SPEC)
divergent.host = SimpleNamespace(JjError=_JjError, _log=None, _refuse_open_folders=None,
                                 _LIST_COMMITS='commit_id ++ "\\n"')
_PIECE_SPEC.loader.exec_module(divergent)
COMMIT_A = "a" * 40
COMMIT_B = "b" * 40


@pytest.mark.parametrize("output,retry,expected", [
    pytest.param("", "squash", ("gone", None), id="gone"),
    pytest.param("a1 published\n", "squash", ("published", "a1"), id="published"),
    pytest.param("b2 current\n", "squash", ("current", "b2"), id="current"),
    pytest.param("c3 behind\n", "squash", ("behind", "c3"), id="behind"),
    pytest.param("only-one-field\n", "squash", _JjError, id="one-field"),
    pytest.param("a b c\n", "squash", _JjError, id="three-fields"),
    pytest.param("a unknown\n", "squash", _JjError, id="unknown-placement"),
    pytest.param(f"{COMMIT_B} current\n{COMMIT_A} behind\n", "squash", (COMMIT_B, COMMIT_A), id="divergent"),
    pytest.param("COMMIT1 current\nCOMMIT2 behind\n", "squash-withdraw", ("COMMIT1", "COMMIT2"),
                 id="divergent-withdraw"),
])
def test_squash_place(output, retry, expected):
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


def test_read_place_asks_jj_where_each_commit_sits(tmp_path, monkeypatch):
    calls = []

    def log(*args):
        calls.append(args)
        return "COMMIT1 current\nCOMMIT2 behind\n"

    monkeypatch.setattr(divergent.host, "_log", log)
    run, config = object(), tmp_path / "settings.toml"
    with pytest.raises(divergent.Divergent) as caught:
        divergent._read_place(tmp_path, "ID", "main", config, run, retry="squash-withdraw")
    assert caught.value.retry == "squash-withdraw"
    assert calls == [(tmp_path, 'change_id(ID)',
                      'commit_id ++ " " ++ if(self.contained_in("::main"), "published", '
                      'if(self.contained_in("main::"), "current", "behind")) ++ "\\n"', config, run)]
