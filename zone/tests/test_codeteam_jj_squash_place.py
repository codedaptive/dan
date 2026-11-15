"""Unit tests for squash placement and rework safety using a fake jj."""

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


@pytest.mark.parametrize("output,expected", [
    ("", ("gone", None)),
    ("a1 published\n", ("published", "a1")),
    ("b2 current\n", ("current", "b2")),
    ("c3 behind\n", ("behind", "c3")),
])
def test_squash_place_single_or_gone(output, expected):
    place = getattr(jj, "_squash_place", None)
    assert callable(place)
    assert place("nxrrlxty", output) == expected


@pytest.mark.parametrize("output", ["only-one-field\n", "a b c\n", "a unknown\n"])
def test_squash_place_rejects_unreadable_line(output):
    place = getattr(jj, "_squash_place", None)
    assert callable(place)
    with pytest.raises(jj.JjError):
        place("nxrrlxty", output)


def test_squash_place_divergence_reports_ordered_full_commits():
    place = getattr(jj, "_squash_place", None)
    assert callable(place)
    with pytest.raises(jj.JjError) as caught:
        place("nxrrlxty", f"{COMMIT_B} current\n{COMMIT_A} behind\n")
    error = caught.value
    assert isinstance(error, jj.Divergent)
    assert error.change_id == "nxrrlxty"
    assert error.commits == (COMMIT_B, COMMIT_A)
    assert all(part in str(error) for part in ("nxrrlxty", COMMIT_B, COMMIT_A, "nothing moved"))


def test_divergent_error_contract():
    divergent = getattr(jj, "Divergent", None)
    assert divergent is not None
    error = divergent("nxrrlxty", (COMMIT_A, COMMIT_B))
    assert isinstance(error, jj.JjError)
    assert error.change_id == "nxrrlxty"
    assert error.commits == (COMMIT_A, COMMIT_B)
    assert all(part in str(error) for part in ("nxrrlxty", COMMIT_A, COMMIT_B, "nothing moved"))


def test_rework_divergent_refuses_without_writes(repo):
    fake = FakeJj(f"{COMMIT_B} current\n{COMMIT_A} behind\n")
    error = invoke(repo, fake)
    assert error is not None
    assert all(part in str(error) for part in ("nxrrlxty", COMMIT_A, COMMIT_B, "nothing moved"))
    assert isinstance(error, jj.Divergent)
    assert error.commits == (COMMIT_B, COMMIT_A)
    assert_no_writes(fake)


def test_rework_behind_refuses_without_writes(repo):
    fake = FakeJj(f"{COMMIT_A} behind\n")
    error = invoke(repo, fake)
    assert error is not None
    assert all(part in str(error) for part in ("zone/a", "nxrrlxty", COMMIT_A, "main", "nothing moved"))
    assert_no_writes(fake)


def test_rework_behind_message_says_what_to_do(repo):
    fake = FakeJj(f"{COMMIT_A} behind\n")
    error = invoke(repo, fake)
    assert str(error) == (
        f"zone zone/a's squash nxrrlxty is at {COMMIT_A}, not on main: main has moved and the zone has not been "
        "moved onto it yet; nothing moved: run squash again once the zone is on main (codeteam-land moves it after "
        "a publish, or at the next queue-run pass once its request folders have joined)"
    )


class FoldersOnSquash(FakeJj):
    def __call__(self, argv, **kwargs):
        if tuple(argv[3:]) == ("log", "--no-graph", "-r", "nxrrlxty:: & working_copies() ~ @", "-T",
                               'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'):
            self.calls.append((tuple(argv[3:]), kwargs["cwd"]))
            return SimpleNamespace(returncode=0, stdout="WO-a-1\n", stderr="")
        return super().__call__(argv, **kwargs)


def test_rework_behind_with_open_folder_waits_without_writes(repo):
    fake = FoldersOnSquash(f"{COMMIT_A} behind\n")
    error = invoke(repo, fake)
    assert isinstance(error, jj.FoldersOpen)
    assert error.folders == ("WO-a-1",)
    assert_no_writes(fake)


@pytest.mark.parametrize("output", ["", f"{COMMIT_A} published\n"], ids=["gone", "published"])
def test_rework_gone_or_published_refuses_without_writes(repo, output):
    fake = FakeJj(output)
    error = invoke(repo, fake)
    assert error is not None
    assert str(error) == "zone zone/a has no squash out to rework: nxrrlxty"
    assert_no_writes(fake)
    assert (PLACE_READ, str(repo / "zone")) in fake.calls


def test_rework_current_reads_placement_then_folds(repo):
    fake = FakeJj(f"{COMMIT_A} current\n")
    assert invoke(repo, fake) is None
    assert (PLACE_READ, str(repo / "zone")) in fake.calls
    assert (("squash", "--from", "nxrrlxty..zone/a", "--into", "nxrrlxty", "-u"), str(repo / "zone")) in fake.calls


@pytest.mark.parametrize("output,expected", [
    ("", None),
    (f"{COMMIT_A} published\n", None),
    (f"{COMMIT_A} behind\n", "nxrrlxty"),
    (f"{COMMIT_A} current\n", "nxrrlxty"),
    (f"{COMMIT_B} current\n{COMMIT_A} behind\n", "nxrrlxty"),
], ids=["gone", "published", "behind", "current", "divergent"])
def test_squash_out_reads_placement_without_writes(repo, output, expected):
    fake = FakeJj(output)
    result = jj.squash_out(repo, repo / "zone", "main", "zone/a", config=repo / "settings.toml", run=fake)
    assert result == expected
    assert (PLACE_READ, str(repo / "zone")) in fake.calls
    assert_no_writes(fake)
