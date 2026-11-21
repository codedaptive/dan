"""Unit tests for divergent squash placement."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


class JjError(Exception):
    pass


SPEC = importlib.util.spec_from_file_location(
    "codeteam_jj_divergent_test", Path(__file__).resolve().parents[2] / "share" / "codeteam_jj_divergent.py"
)
divergent = importlib.util.module_from_spec(SPEC)
divergent.host = SimpleNamespace(JjError=JjError, _log=None, _refuse_open_folders=None,
                                 _LIST_COMMITS='commit_id ++ "\\n"')
SPEC.loader.exec_module(divergent)

COMMIT_A = "a" * 40
COMMIT_B = "b" * 40


@pytest.mark.parametrize("output,expected", [
    pytest.param("", ("gone", None), id="gone"),
    pytest.param("a1 published\n", ("published", "a1"), id="published"),
    pytest.param("b2 current\n", ("current", "b2"), id="current"),
    pytest.param("c3 behind\n", ("behind", "c3"), id="behind"),
    pytest.param("only-one-field\n", None, id="one-field"),
    pytest.param("a b c\n", None, id="three-fields"),
    pytest.param("a unknown\n", None, id="unknown-placement"),
])
def test_squash_place(output, expected):
    if expected is None:
        with pytest.raises(JjError):
            divergent._squash_place("nxrrlxty", output)
    else:
        assert divergent._squash_place("nxrrlxty", output) == expected


def test_squash_place_divergence_reports_ordered_full_commits():
    with pytest.raises(divergent.Divergent) as caught:
        divergent._squash_place("nxrrlxty", f"{COMMIT_B} current\n{COMMIT_A} behind\n")
    assert caught.value.change_id == "nxrrlxty"
    assert caught.value.commits == (COMMIT_B, COMMIT_A)
    assert str(caught.value) == (
        "change nxrrlxty is divergent: commits bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb, "
        "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa; nothing moved: abandon the stale one "
        "(jj abandon <commit>), then run squash again"
    )


@pytest.mark.parametrize("change,options,retry,message", [
    pytest.param("nxrrlxty", {}, "squash",
                 "change nxrrlxty is divergent: commits COMMIT1, COMMIT2; nothing moved: "
                 "abandon the stale one (jj abandon <commit>), then run squash again", id="default"),
    pytest.param("ID", {"retry": "squash-withdraw"}, "squash-withdraw",
                 "change ID is divergent: commits COMMIT1, COMMIT2; nothing moved: "
                 "abandon the stale one (jj abandon <commit>), then run squash-withdraw again", id="withdraw"),
])
def test_divergent_error_contract(change, options, retry, message):
    error = divergent.Divergent(change, ["COMMIT1", "COMMIT2"], **options)
    assert isinstance(error, JjError)
    assert error.change_id == change
    assert error.commits == ("COMMIT1", "COMMIT2")
    assert error.retry == retry
    assert str(error) == message


def test_squash_place_passes_retry_to_divergent():
    with pytest.raises(divergent.Divergent) as caught:
        divergent._squash_place("ID", "COMMIT1 current\nCOMMIT2 behind\n", retry="squash-withdraw")
    assert caught.value.retry == "squash-withdraw"
    assert str(caught.value) == (
        "change ID is divergent: commits COMMIT1, COMMIT2; nothing moved: "
        "abandon the stale one (jj abandon <commit>), then run squash-withdraw again"
    )


def test_read_place_passes_retry_to_divergent(tmp_path, monkeypatch):
    config = tmp_path / "settings.toml"
    calls = []
    run = object()

    def log(*args):
        calls.append(args)
        return "COMMIT1 current\nCOMMIT2 behind\n"

    monkeypatch.setattr(divergent.host, "_log", log)
    with pytest.raises(divergent.Divergent) as caught:
        divergent._read_place(tmp_path, "ID", "main", config, run, retry="squash-withdraw")
    assert str(caught.value) == (
        "change ID is divergent: commits COMMIT1, COMMIT2; nothing moved: "
        "abandon the stale one (jj abandon <commit>), then run squash-withdraw again"
    )
    assert calls == [(tmp_path, 'change_id(ID)',
                      'commit_id ++ " " ++ if(self.contained_in("::main"), "published", '
                      'if(self.contained_in("main::"), "current", "behind")) ++ "\\n"', config, run)]
