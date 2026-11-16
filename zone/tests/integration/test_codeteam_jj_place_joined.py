"""Placement interactions between codeteam_jj and its divergent child."""

import importlib.machinery
import importlib.util
from contextlib import contextmanager, nullcontext
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest


pytestmark = [
    pytest.mark.skipif(
        os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
        reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
    ),
]

SPEC = importlib.util.spec_from_file_location(
    "codeteam_jj_place_joined", Path(__file__).resolve().parents[3] / "share" / "codeteam_jj.py"
)
jj = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(jj)


def test_divergent_class_is_exported_by_jj():
    assert jj.Divergent is jj._divergent.Divergent
    assert issubclass(jj._divergent.Divergent, jj.JjError)


@pytest.mark.parametrize("name", ["_PLACES", "_squash_place", "_read_place", "_refuse_unplaced"])
def test_moved_names_are_absent_from_jj(name):
    assert getattr(jj, name, None) is None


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


def test_rework_divergent_refuses_without_writes(repo):
    fake = FakeJj(f"{COMMIT_B} current\n{COMMIT_A} behind\n")
    error = invoke(repo, fake)
    assert error is not None
    assert str(error) == (
        "change nxrrlxty is divergent: commits bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb, "
        "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa; nothing moved: abandon the stale one "
        "(jj abandon <commit>), then run squash again"
    )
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
    (f"{COMMIT_B} current\n{COMMIT_A} behind\n", "nxrrlxty"),
], ids=["divergent"])
def test_squash_out_reads_placement_without_writes(repo, output, expected):
    fake = FakeJj(output)
    result = jj.squash_out(repo, repo / "zone", "main", "zone/a", config=repo / "settings.toml", run=fake)
    assert result == expected
    assert (PLACE_READ, str(repo / "zone")) in fake.calls
    assert_no_writes(fake)


ROOT = Path(__file__).resolve().parents[3]
RECORD = Path("R/.jj/codeteam-squash-zone%2Fapp")
PLACE = ("log", "--no-graph", "-r", "change_id(ID)", "-T", 'commit_id ++ " " ++ if(self.contained_in("::main"), "published", if(self.contained_in("main::"), "current", "behind")) ++ "\\n"')
OPEN = ("log", "--no-graph", "-r", "ID:: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"')
WORK = ("log", "--no-graph", "-r", "ID..zone/app", "-T", 'commit_id ++ "\\n"')
CONFLICTS = ("log", "--no-graph", "-r", "main..zone/app", "-T", 'if(conflict, commit_id ++ "\\n")')


def load_jj(name):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "share" / "codeteam_jj.py"))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        loader.exec_module(module)
    finally:
        sys.modules.pop(name, None)
    return module


def load_jj_withdraw(jj):
    spec = importlib.util.spec_from_file_location("land_v55.jj_withdraw", ROOT / "bin" / "land_v55" / "jj_withdraw.py")
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(codeteam_jj=jj)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def withdraw_jj():
    return load_jj("codeteam_jj_withdraw_test")


@pytest.fixture
def fake(monkeypatch, withdraw_jj):
    jj = withdraw_jj
    files = {Path("R/.jj"): None, Path("settings.toml"): "config", RECORD: "ID\n"}
    calls = []
    locks = []
    responses = {
        ("--version",): (0, "jj 0.47.1\n", ""),
        PLACE: (0, "COMMIT current\n", ""),
        OPEN: (0, "", ""),
        WORK: (0, "COMMIT\n", ""),
        ("abandon", "ID"): (0, "", ""),
        ("new", "zone/app"): (0, "", ""),
        ("bookmark", "set", "zone/app", "-r", "main", "--allow-backwards"): (0, "", ""),
        CONFLICTS: (0, "", ""),
    }

    def is_file(path):
        return path in files and files[path] is not None

    def is_dir(path):
        return path in files and files[path] is None

    def read_text(path, *args, **kwargs):
        if not is_file(path):
            raise FileNotFoundError(str(path))
        return files[path]

    def unlink(path, missing_ok=False):
        assert missing_ok is True
        files.pop(path, None)
        calls.append(("unlink", path))

    def no_files(*args, **kwargs):
        raise AssertionError("unexpected real filesystem or subprocess access")

    monkeypatch.setattr(Path, "is_file", is_file)
    monkeypatch.setattr(Path, "is_dir", is_dir)
    monkeypatch.setattr(Path, "read_text", read_text)
    monkeypatch.setattr(Path, "unlink", unlink)
    monkeypatch.setattr(Path, "open", no_files)
    monkeypatch.setattr(Path, "stat", no_files)
    monkeypatch.setattr(Path, "write_text", no_files)
    monkeypatch.setattr(Path, "mkdir", no_files)
    monkeypatch.setattr(subprocess, "run", no_files)

    def run(argv, **kwargs):
        assert argv[:3] == ["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"']
        assert kwargs["cwd"] == "zone_folder"
        command = tuple(argv[3:])
        calls.append(command)
        code, stdout, stderr = responses[command]
        return SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)

    @contextmanager
    def lock(path):
        locks.append(path)
        yield

    module = load_jj_withdraw(jj)

    def withdraw(origin="main", zone="zone/app", **kwargs):
        return module.jj_withdraw("R", "zone_folder", origin, zone, config="settings.toml", run=run, lock=lock, **kwargs)

    return SimpleNamespace(files=files, calls=calls, locks=locks, responses=responses, withdraw=withdraw)
@pytest.mark.parametrize("output", ["COMMIT\n", "COMMIT elsewhere\n", "COMMIT current extra\n"])
def test_withdraw_refuses_malformed_squash_identity(fake, withdraw_jj, output):
    jj = withdraw_jj
    fake.responses[PLACE] = (0, output, "")
    with pytest.raises(jj.JjError) as caught:
        fake.withdraw()
    assert str(caught.value).startswith("cannot read the squash's place from ")
    assert fake.calls == [("--version",), PLACE]
    assert fake.files[RECORD] == "ID\n"
def test_withdraw_refuses_divergent_squash_before_writes_or_keep(fake, withdraw_jj):
    jj = withdraw_jj
    fake.responses[PLACE] = (0, "COMMIT1 current\nCOMMIT2 behind\n", "")
    kept = []
    with pytest.raises(jj.Divergent) as caught:
        fake.withdraw(keep=kept.append)
    assert caught.value.change_id == "ID"
    assert caught.value.commits == ("COMMIT1", "COMMIT2")
    assert str(caught.value) == (
        "change ID is divergent: commits COMMIT1, COMMIT2; nothing moved: "
        "abandon the stale one (jj abandon <commit>), then run squash-withdraw again"
    )
    assert kept == []
    assert not any(call[0] in ("bookmark", "abandon", "new") for call in fake.calls)
    assert fake.files[RECORD] == "ID\n"
@pytest.fixture
def joined_jj(tmp_path, monkeypatch):
    (tmp_path / "settings.toml").write_text("[user]\nname = 'test'\n")
    monkeypatch.setenv("CODETEAM_JJ_TEST_MARKER", "preserved")
    monkeypatch.setenv("CODETEAM_EXPECTED_CONFIG", str(tmp_path / "settings.toml"))
    monkeypatch.setenv("JJ_CONFIG", "must-be-overridden")
    return load_jj("codeteam_jj_joined_rework")


class FakeRunner:
    def __init__(self, version="jj 0.47.1\n", fail_command=None, events=None, responses=None):
        self.version = version
        self.fail_command = fail_command
        self.events = events if events is not None else []
        self.responses = responses if responses is not None else {}

    def __call__(self, argv, **kwargs):
        self.events.append(("run", list(argv), kwargs))
        if argv[0] == "/opt/homebrew/bin/git":
            command = argv[1:]
        else:
            assert argv[:3] == ["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"']
            assert argv[3] != "config"
            command = argv[3:]
        assert set(kwargs) == {"cwd", "env", "capture_output", "text", "stdin"}
        assert kwargs["env"]["CODETEAM_JJ_TEST_MARKER"] == "preserved"
        assert kwargs["env"]["JJ_CONFIG"] == os.environ["CODETEAM_EXPECTED_CONFIG"]
        expected_env = {**os.environ, "JJ_CONFIG": os.environ["CODETEAM_EXPECTED_CONFIG"]}
        if argv[0] == "/opt/homebrew/bin/jj":
            expected_env["XDG_CONFIG_HOME"] = str(Path(os.environ["CODETEAM_EXPECTED_CONFIG"]).absolute().parent / "jj-config-home")
        assert kwargs["env"] == expected_env
        assert kwargs["env"] is not os.environ
        assert isinstance(kwargs["cwd"], str)
        assert kwargs["capture_output"] is True
        assert kwargs["text"] is True
        assert kwargs["stdin"] == subprocess.DEVNULL
        if command == self.fail_command:
            return SimpleNamespace(returncode=7, stdout="", stderr="  operation failed \n")
        if command == ["--version"]:
            return SimpleNamespace(returncode=0, stdout=self.version, stderr="")
        response = self.responses.get(tuple(command), (0, "", ""))
        if isinstance(response, list):
            response = response.pop(0)
        code, stdout, stderr = response
        return SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)


def fake_lock(events):
    @contextmanager
    def lock(path):
        events.append(("enter", path))
        try:
            yield
        finally:
            events.append(("exit", path))
    return lock


def call_event(argv, cwd):
    env = {**os.environ, "JJ_CONFIG": os.environ["CODETEAM_EXPECTED_CONFIG"]}
    if argv[0] == "/opt/homebrew/bin/jj":
        env["XDG_CONFIG_HOME"] = str(Path(os.environ["CODETEAM_EXPECTED_CONFIG"]).absolute().parent / "jj-config-home")
    return ("run", argv, {"cwd": str(cwd), "env": env,
                          "capture_output": True, "text": True, "stdin": subprocess.DEVNULL})


def jj_event(cwd, *args):
    return call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', *args], cwd)


def place_read(change, origin):
    # The one jj log that rework and squash_out make to place a squash's commits against origin.
    return ("log", "--no-graph", "-r", f"change_id({change})", "-T",
            f'commit_id ++ " " ++ if(self.contained_in("::{origin}"), "published", '
            f'if(self.contained_in("{origin}::"), "current", "behind")) ++ "\\n"')
@pytest.mark.parametrize("case", ["published", "nothing"])
def test_land_publish_rework_refusals(joined_jj, tmp_path, case):
    jj = joined_jj
    (tmp_path / ".jj").mkdir()
    record = tmp_path / ".jj" / "codeteam-squash-zone-a"
    if case != "missing":
        record.write_text("" if case == "empty" else "nxrrlxty\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, responses={place_read("nxrrlxty", "main"): (0, "c0ffee current\n" if case == "nothing" else "c0ffee published\n", "")})
    with pytest.raises(jj.JjError) as caught:
        jj.rework(tmp_path, folder, "main", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
    messages = {"missing": "zone zone-a has no squash to rework", "empty": "zone zone-a has no squash to rework", "published": "zone zone-a has no squash out to rework: nxrrlxty", "nothing": "zone zone-a has nothing to fold into nxrrlxty"}
    assert str(caught.value) == messages[case]
    expected = [jj_event(folder, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock")]
    if case in ("published", "nothing"):
        expected.append(jj_event(folder, *place_read("nxrrlxty", "main")))
    if case == "nothing":
        expected.append(jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty..zone-a", "-T", 'commit_id ++ "\\n"'))
    expected.append(("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"))
    assert events == expected
def try_locks(events, blocked=()):
    @contextmanager
    def lock(path):
        events.append(("enter", path))
        try:
            yield path.name not in blocked
        finally:
            events.append(("exit", path))
    return lock
def test_land_publish_move_divergent_squash_fails_before_rebase(joined_jj, tmp_path):
    jj = joined_jj
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone%2Fa").write_text("zvkzwmto\n")
    events = []
    folders = {"zone/a": tmp_path / "a", "zone/b": tmp_path / "b"}
    fake = FakeRunner(events=events, responses={
        place_read("zvkzwmto", "main"): (0, "1111aaaa behind\n2222bbbb current\n", ""),
    })
    result = jj.move_zones(tmp_path, "main", folders, config=tmp_path / "settings.toml", run=fake, try_lock=try_locks(events))
    assert result == {
        "zone/a": jj.ZoneMove("failed", {}, None, None, "change zvkzwmto is divergent: commits 1111aaaa, 2222bbbb; nothing moved: abandon the stale one (jj abandon <commit>), then run squash again"),
        "zone/b": jj.ZoneMove("moved", {}, None, None, None),
    }
    assert events == [jj_event(tmp_path, "--version"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone%2Fa.lock"),
        jj_event(folders["zone/a"], *place_read("zvkzwmto", "main")),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone%2Fa.lock"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone%2Fb.lock"),
        jj_event(folders["zone/b"], "log", "--no-graph", "-r", "roots(main..(zone/b | @)):: & working_copies() ~ @", "-T", 'commit_id ++ "\\n"'),
        jj_event(folders["zone/b"], "rebase", "-s", "roots(main..(zone/b | @))", "-o", "main"),
        jj_event(folders["zone/b"], "log", "--no-graph", "--reversed", "-r", "main..(zone/b | @)", "-T", 'if(conflict, change_id ++ "\\n")'),
        jj_event(folders["zone/b"], "log", "--no-graph", "-r", "main..zone/b", "-T", 'commit_id ++ "\\n"'),
        jj_event(folders["zone/b"], "bookmark", "move", "zone/b", "--to", "main"),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone%2Fb.lock")]
def test_rework_message_none_without_fold_refuses(joined_jj, tmp_path):
    jj = joined_jj
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone-a").write_text("nxrrlxty\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, responses={
        place_read("nxrrlxty", "main"): (0, "c0ffee current\n", ""),
    })
    with pytest.raises(jj.JjError) as caught:
        jj.rework(tmp_path, folder, "main", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events), message=None)
    assert str(caught.value) == "zone zone-a has nothing to fold into nxrrlxty"
    assert events == [
        jj_event(folder, "--version"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
        jj_event(folder, *place_read("nxrrlxty", "main")),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty..zone-a", "-T", 'commit_id ++ "\\n"'),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
    ]
@pytest.mark.parametrize("case,error", [
    ("published", "zone zone-a has no squash out to rework: nxrrlxty"),
])
def test_rework_message_earlier_refusals(joined_jj, tmp_path, case, error):
    jj = joined_jj
    (tmp_path / ".jj").mkdir()
    if case == "published":
        (tmp_path / ".jj" / "codeteam-squash-zone-a").write_text("nxrrlxty\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, responses={place_read("nxrrlxty", "main"): (0, "c0ffee published\n", "")})
    with pytest.raises(jj.JjError) as caught:
        jj.rework(tmp_path, folder, "main", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events), message="land wo-x")
    assert str(caught.value) == error
    expected = [jj_event(folder, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock")]
    if case == "published":
        expected.append(jj_event(folder, *place_read("nxrrlxty", "main")))
    expected.append(("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"))
    assert events == expected
