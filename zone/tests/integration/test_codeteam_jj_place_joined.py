"""Placement interactions between codeteam_jj and its divergent child, through rework, squash_out and land's
jj_withdraw."""

import importlib.util
from contextlib import contextmanager, nullcontext
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest


pytestmark = [
    pytest.mark.skipif(
        os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
        reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
    ),
]

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location("codeteam_jj_place_joined", ROOT / "share" / "codeteam_jj.py")
jj = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(jj)


COMMIT_A = "a" * 40
COMMIT_B = "b" * 40
PLACE_READ = (
    "log", "--no-graph", "-r", "change_id(nxrrlxty)", "-T",
    'commit_id ++ " " ++ if(self.contained_in("::main"), "published", '
    'if(self.contained_in("main::"), "current", "behind")) ++ "\\n"',
)


class FakeJj:
    """Answers the placement read with output and the open-folders read with folders."""

    def __init__(self, output, folders=""):
        self.output = output
        self.folders = folders
        self.calls = []

    def __call__(self, argv, **kwargs):
        command = tuple(argv[3:])
        self.calls.append((command, kwargs["cwd"]))
        if command == ("--version",):
            output = "jj 0.47.1\n"
        elif command == PLACE_READ:
            output = self.output
        elif command == ("log", "--no-graph", "-r", "nxrrlxty:: & working_copies() ~ @", "-T",
                         'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'):
            output = self.folders
        elif command == ("log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'):
            output = "" if not self.output or self.output.endswith(" published\n") else "nxrrlxty\n"
        elif command == ("log", "--no-graph", "-r", "nxrrlxty..zone/a", "-T", 'commit_id ++ "\\n"'):
            output = "pending\n"
        elif command == ("log", "--no-graph", "-r", "nxrrlxty..zone/a", "-T", 'change_id ++ " " ++ commit_id ++ "\\n"'):
            output = "firstoriginal c1\nsecondoriginal c2\n"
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


@pytest.mark.parametrize("output,folders,case", [
    pytest.param(f"{COMMIT_B} current\n{COMMIT_A} behind\n", "", "divergent", id="divergent"),
    pytest.param(f"{COMMIT_A} behind\n", "", "behind", id="behind"),
    pytest.param(f"{COMMIT_A} behind\n", "WO-a-1\n", "open", id="behind-with-open-folder"),
    pytest.param("", "", "gone", id="gone"),
    pytest.param(f"{COMMIT_A} current\n", "", "current", id="current"),
    pytest.param("only-one-field\n", "", "malformed", id="one-field"),
    pytest.param("a b c\n", "", "malformed", id="three-fields"),
])
def test_rework_placement(repo, output, folders, case):
    fake = FakeJj(output, folders)
    try:
        jj.rework(repo, repo / "zone", "main", "zone/a", config=repo / "settings.toml",
                  run=fake, lock=lambda _: nullcontext(), message="revised")
        error = None
    except jj.JjError as caught:
        error = caught
    if case == "current":
        assert error is None
        read = (("log", "--no-graph", "-r", "nxrrlxty..zone/a", "-T", 'change_id ++ " " ++ commit_id ++ "\\n"'), str(repo / "zone"))
        fold = (("squash", "--from", "nxrrlxty..zone/a", "--into", "nxrrlxty", "-u"), str(repo / "zone"))
        assert read in fake.calls
        assert fake.calls.index(read) < fake.calls.index(fold)
        assert (repo / ".jj" / "codeteam-carried-zone%2Fa").read_text() == "firstoriginal c1\nsecondoriginal c2\n"
        return
    assert_no_writes(fake)
    if case == "divergent":
        assert isinstance(error, jj.Divergent)
        assert error.commits == (COMMIT_B, COMMIT_A)
        assert all(token in str(error) for token in ("nxrrlxty", COMMIT_B, COMMIT_A, "wait", "run squash again"))
        assert "jj abandon" not in str(error)
    elif case == "behind":
        assert all(part in str(error) for part in ("zone/a", "nxrrlxty", COMMIT_A, "main", "nothing moved", "codeteam-land", "run squash again"))
    elif case == "open":
        assert isinstance(error, jj.FoldersOpen)
        assert error.folders == ("WO-a-1",)
    elif case == "malformed":
        assert output.strip() in str(error)
    else:
        assert str(error) == "zone zone/a has no squash out to rework: nxrrlxty"
        assert (PLACE_READ, str(repo / "zone")) in fake.calls


def test_squash_out_reads_divergent_placement_without_writes(repo):
    fake = FakeJj(f"{COMMIT_B} current\n{COMMIT_A} behind\n")
    assert jj.squash_out(repo, repo / "zone", "main", "zone/a", config=repo / "settings.toml", run=fake) == "nxrrlxty"
    assert (PLACE_READ, str(repo / "zone")) in fake.calls
    assert_no_writes(fake)


RECORD = Path("R/.jj/codeteam-squash-zone%2Fapp")
PLACE = ("log", "--no-graph", "-r", "change_id(ID)", "-T", 'commit_id ++ " " ++ if(self.contained_in("::main"), "published", if(self.contained_in("main::"), "current", "behind")) ++ "\\n"')


@pytest.fixture
def withdraw(monkeypatch):
    """land's jj_withdraw on this codeteam_jj, with the files in a dict and jj answered from responses; any other
    file or process access fails the test."""
    files = {Path("R/.jj"): None, Path("settings.toml"): "config", RECORD: "ID\n"}
    calls = []
    responses = {("--version",): (0, "jj 0.47.1\n", ""), PLACE: (0, "COMMIT current\n", "")}

    def read_text(path, *args, **kwargs):
        if files.get(path) is None:
            raise FileNotFoundError(str(path))
        return files[path]

    def no_files(*args, **kwargs):
        raise AssertionError("unexpected real filesystem or subprocess access")

    # The fake files hold no manifest, so the session's CODETEAM_MANIFEST is cleared: history() then answers "jj"
    # without reading one.
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    monkeypatch.setattr(Path, "is_file", lambda path: files.get(path) is not None)
    monkeypatch.setattr(Path, "is_dir", lambda path: path in files and files[path] is None)
    monkeypatch.setattr(Path, "read_text", read_text)
    for name in ("unlink", "open", "stat", "write_text", "mkdir"):
        monkeypatch.setattr(Path, name, no_files)
    monkeypatch.setattr(subprocess, "run", no_files)

    def run(argv, **kwargs):
        assert argv[:3] == ["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"']
        assert kwargs["cwd"] == "zone_folder"
        calls.append(tuple(argv[3:]))
        code, stdout, stderr = responses[tuple(argv[3:])]
        return SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)

    @contextmanager
    def lock(path):
        yield

    spec = importlib.util.spec_from_file_location("land_v55.jj_withdraw", ROOT / "bin" / "land_v55" / "jj_withdraw.py")
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(codeteam_jj=jj)
    spec.loader.exec_module(module)

    def call(**kwargs):
        return module.jj_withdraw("R", "zone_folder", "main", "zone/app", config="settings.toml", run=run, lock=lock,
                                  **kwargs)

    return SimpleNamespace(files=files, calls=calls, responses=responses, call=call)


def test_withdraw_refuses_malformed_squash_identity(withdraw):
    withdraw.responses[PLACE] = (0, "COMMIT\n", "")
    with pytest.raises(jj.JjError) as caught:
        withdraw.call()
    assert str(caught.value).startswith("cannot read the squash's place from ")
    assert withdraw.calls == [("--version",), PLACE]
    assert withdraw.files[RECORD] == "ID\n"


def test_withdraw_refuses_divergent_squash_before_writes_or_keep(withdraw):
    withdraw.responses[PLACE] = (0, "COMMIT1 current\nCOMMIT2 behind\n", "")
    kept = []
    with pytest.raises(jj.Divergent) as caught:
        withdraw.call(keep=kept.append)
    assert caught.value.change_id == "ID"
    assert caught.value.commits == ("COMMIT1", "COMMIT2")
    assert all(token in str(caught.value) for token in
               ("ID", "COMMIT1", "COMMIT2", "wait", "run squash-withdraw again"))
    assert "jj abandon" not in str(caught.value)
    assert kept == []
    assert withdraw.calls == [("--version",), PLACE]
    assert withdraw.files[RECORD] == "ID\n"
