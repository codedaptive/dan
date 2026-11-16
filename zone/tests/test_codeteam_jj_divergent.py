"""Unit tests for divergent squash placement."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


SPEC = importlib.util.spec_from_file_location(
    "codeteam_jj_divergent_test", Path(__file__).resolve().parents[2] / "share" / "codeteam_jj.py"
)
jj = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(jj)

COMMIT_A = "a" * 40
COMMIT_B = "b" * 40


@pytest.mark.parametrize("output,expected", [
    ("", ("gone", None)),
    ("a1 published\n", ("published", "a1")),
    ("b2 current\n", ("current", "b2")),
    ("c3 behind\n", ("behind", "c3")),
])
def test_squash_place_single_or_gone(output, expected):
    assert jj._divergent._squash_place("nxrrlxty", output) == expected


@pytest.mark.parametrize("output", ["only-one-field\n", "a b c\n", "a unknown\n"])
def test_squash_place_rejects_unreadable_line(output):
    with pytest.raises(jj.JjError):
        jj._divergent._squash_place("nxrrlxty", output)


def test_squash_place_divergence_reports_ordered_full_commits():
    with pytest.raises(jj._divergent.Divergent) as caught:
        jj._divergent._squash_place("nxrrlxty", f"{COMMIT_B} current\n{COMMIT_A} behind\n")
    assert caught.value.change_id == "nxrrlxty"
    assert caught.value.commits == (COMMIT_B, COMMIT_A)
    assert str(caught.value) == (
        "change nxrrlxty is divergent: commits bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb, "
        "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa; nothing moved: abandon the stale one "
        "(jj abandon <commit>), then run squash again"
    )


def test_divergent_error_contract():
    error = jj._divergent.Divergent("nxrrlxty", ["COMMIT1", "COMMIT2"])
    assert isinstance(error, jj.JjError)
    assert error.change_id == "nxrrlxty"
    assert error.commits == ("COMMIT1", "COMMIT2")
    assert error.retry == "squash"
    assert str(error) == (
        "change nxrrlxty is divergent: commits COMMIT1, COMMIT2; nothing moved: "
        "abandon the stale one (jj abandon <commit>), then run squash again"
    )


def test_divergent_class_is_exported_by_jj():
    assert jj.Divergent is jj._divergent.Divergent
    assert issubclass(jj._divergent.Divergent, jj.JjError)


def test_divergent_retry_message():
    error = jj._divergent.Divergent("ID", ["COMMIT1", "COMMIT2"], retry="squash-withdraw")
    assert error.retry == "squash-withdraw"
    assert str(error) == (
        "change ID is divergent: commits COMMIT1, COMMIT2; nothing moved: "
        "abandon the stale one (jj abandon <commit>), then run squash-withdraw again"
    )


def test_squash_place_passes_retry_to_divergent():
    with pytest.raises(jj._divergent.Divergent) as caught:
        jj._divergent._squash_place("ID", "COMMIT1 current\nCOMMIT2 behind\n", retry="squash-withdraw")
    assert caught.value.retry == "squash-withdraw"
    assert str(caught.value) == (
        "change ID is divergent: commits COMMIT1, COMMIT2; nothing moved: "
        "abandon the stale one (jj abandon <commit>), then run squash-withdraw again"
    )


def test_read_place_passes_retry_to_divergent(tmp_path):
    config = tmp_path / "settings.toml"
    config.write_text("")
    calls = []

    def run(argv, **kwargs):
        calls.append((tuple(argv[3:]), kwargs["cwd"]))
        return SimpleNamespace(returncode=0, stdout="COMMIT1 current\nCOMMIT2 behind\n", stderr="")

    with pytest.raises(jj._divergent.Divergent) as caught:
        jj._divergent._read_place(tmp_path, "ID", "main", config, run, retry="squash-withdraw")
    assert str(caught.value) == (
        "change ID is divergent: commits COMMIT1, COMMIT2; nothing moved: "
        "abandon the stale one (jj abandon <commit>), then run squash-withdraw again"
    )
    assert calls == [(('log', '--no-graph', '-r', 'change_id(ID)', '-T',
                       'commit_id ++ " " ++ if(self.contained_in("::main"), "published", '
                       'if(self.contained_in("main::"), "current", "behind")) ++ "\\n"'), str(tmp_path))]


@pytest.mark.parametrize("name", ["_PLACES", "_squash_place", "_read_place", "_refuse_unplaced"])
def test_moved_names_are_absent_from_jj(name):
    assert getattr(jj, name, None) is None
