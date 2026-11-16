"""Unit tests for rework delegation and squash_out using a fake jj."""

import importlib.util
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest


SPEC = importlib.util.spec_from_file_location(
    "codeteam_jj_place_test", Path(__file__).resolve().parents[2] / "share" / "codeteam_jj.py"
)
jj = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(jj)

CHANGE = "nxrrlxty"
COMMIT_A = "a" * 40
COMMIT_B = "b" * 40
PLACE_READ = (
    "log", "--no-graph", "-r", "change_id(nxrrlxty)", "-T",
    'commit_id ++ " " ++ if(self.contained_in("::main"), "published", '
    'if(self.contained_in("main::"), "current", "behind")) ++ "\\n"',
)


class FakeJj:
    def __init__(self, output):
        self.output = output
        self.calls = []

    def __call__(self, argv, **kwargs):
        command = tuple(argv[3:])
        self.calls.append((command, kwargs["cwd"]))
        if command == ("--version",):
            output = "jj 0.47.1\n"
        elif command == PLACE_READ:
            output = self.output
        elif command == ("log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'):
            output = "" if not self.output or self.output.endswith(" published\n") else "nxrrlxty\n"
        elif command == ("log", "--no-graph", "-r", "nxrrlxty..zone/a", "-T", 'commit_id ++ "\\n"'):
            output = "pending\n"
        elif command == ("log", "--no-graph", "-r", "@-", "-T", 'change_id ++ "\\n"'):
            output = "nxrrlxty\n"
        elif command == ("log", "--no-graph", "-r", "nxrrlxty", "-T", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'):
            output = f"nxrrlxty {COMMIT_B} clean\n"
        else:
            output = ""
        return SimpleNamespace(returncode=0, stdout=output, stderr="")


@pytest.fixture
def repo(tmp_path):
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone%2Fa").write_text("nxrrlxty\n")
    (tmp_path / "settings.toml").write_text("")
    return tmp_path


def invoke(repo, fake):
    try:
        jj.rework(repo, repo / "zone", "main", "zone/a", config=repo / "settings.toml",
                  run=fake, lock=lambda _: nullcontext(), message="revised")
    except jj.JjError as error:
        return error
    return None


def assert_no_writes(fake):
    assert not [command for command, _ in fake.calls if command[0] in {"squash", "bookmark", "new", "describe"}]


@pytest.mark.parametrize("failure", ["divergent", "behind", "open", "gone"])
def test_rework_propagates_child_refusal_without_writes(repo, monkeypatch, failure):
    fake = FakeJj("")
    errors = {
        "divergent": jj.Divergent(CHANGE, [COMMIT_B, COMMIT_A]),
        "behind": jj.JjError("behind"),
        "open": jj.FoldersOpen("zone/a", ["WO-a-1"]),
        "gone": jj.JjError("gone"),
    }
    calls = []

    def refuse(*args):
        calls.append(args)
        raise errors[failure]

    monkeypatch.setattr(jj, "_divergent", SimpleNamespace(_rework_folds=refuse))
    assert invoke(repo, fake) is errors[failure]
    assert calls == [(repo / "zone", CHANGE, "main", "zone/a", "revised", repo / "settings.toml", fake)]
    assert_no_writes(fake)


def test_rework_folds_when_child_reports_pending_work(repo, monkeypatch):
    fake = FakeJj("")
    calls = []

    def folds(*args):
        calls.append(args)
        return True

    monkeypatch.setattr(jj, "_divergent", SimpleNamespace(_rework_folds=folds))
    assert invoke(repo, fake) is None
    assert calls == [(repo / "zone", CHANGE, "main", "zone/a", "revised", repo / "settings.toml", fake)]
    assert (("squash", "--from", "nxrrlxty..zone/a", "--into", "nxrrlxty", "-u"), str(repo / "zone")) in fake.calls


@pytest.mark.parametrize("output,expected", [
    ("", None),
    (f"{COMMIT_A} published\n", None),
    (f"{COMMIT_A} behind\n", "nxrrlxty"),
    (f"{COMMIT_A} current\n", "nxrrlxty"),
], ids=["gone", "published", "behind", "current"])
def test_squash_out_reads_placement_without_writes(repo, output, expected):
    fake = FakeJj(output)
    result = jj.squash_out(repo, repo / "zone", "main", "zone/a", config=repo / "settings.toml", run=fake)
    assert result == expected
    assert (PLACE_READ, str(repo / "zone")) in fake.calls
    assert_no_writes(fake)


def test_squash_out_counts_divergent_child_as_out(repo, monkeypatch):
    fake = FakeJj("")
    reads = []

    def read_place(*args):
        reads.append(args)
        raise jj.Divergent("nxrrlxty", [COMMIT_B, COMMIT_A])

    monkeypatch.setattr(jj, "_divergent", SimpleNamespace(_read_place=read_place))
    result = jj.squash_out(repo, repo / "zone", "main", "zone/a", config=repo / "settings.toml", run=fake)
    assert result == "nxrrlxty"
    assert reads == [(repo / "zone", "nxrrlxty", "main", repo / "settings.toml", fake)]
    assert_no_writes(fake)
