"""Tests for squash_out placement using a fake jj."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


SPEC = importlib.util.spec_from_file_location(
    "codeteam_jj_place_test", Path(__file__).resolve().parents[2] / "share" / "codeteam_jj.py"
)
jj = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(jj)

COMMIT_A = "a" * 40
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


def assert_no_writes(fake):
    assert not [command for command, _ in fake.calls if command[0] in {"squash", "bookmark", "new", "describe"}]


@pytest.mark.parametrize("output,expected", [
    pytest.param(f"{COMMIT_A} behind\n", "nxrrlxty", id="behind"),
])
def test_squash_out_reads_placement_without_writes(repo, output, expected):
    fake = FakeJj(output)
    result = jj.squash_out(repo, repo / "zone", "main", "zone/a", config=repo / "settings.toml", run=fake)
    assert result == expected
    assert (PLACE_READ, str(repo / "zone")) in fake.calls
    assert_no_writes(fake)

