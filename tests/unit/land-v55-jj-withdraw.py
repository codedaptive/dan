import importlib.machinery
import importlib.util
from contextlib import contextmanager
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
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
def jj():
    return load_jj("codeteam_jj_withdraw_test")


@pytest.fixture
def fake(monkeypatch, jj):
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


@pytest.mark.parametrize("origin,zone,message", [
    ("", "zone/app", "an origin revision is required"),
    ("main", "", "a zone name is required"),
])
def test_withdraw_requires_origin_and_zone(fake, origin, zone, message):
    with pytest.raises(ValueError) as caught:
        fake.withdraw(origin, zone)
    assert str(caught.value) == message
    assert fake.calls == []
    assert fake.locks == []


def test_withdraw_requires_jj_repository(fake, jj):
    del fake.files[Path("R/.jj")]
    with pytest.raises(jj.JjError) as caught:
        fake.withdraw()
    assert str(caught.value) == "no jj repository at R"
    assert fake.calls == []
    assert fake.locks == []


@pytest.mark.parametrize("record", [None, ""])
def test_withdraw_requires_a_record(fake, jj, record):
    if record is None:
        del fake.files[RECORD]
    else:
        fake.files[RECORD] = record
    with pytest.raises(jj.JjError) as caught:
        fake.withdraw()
    assert str(caught.value) == "zone zone/app has no squash to withdraw"
    assert fake.calls == [("--version",)]
    assert fake.files.get(RECORD) == record


@pytest.mark.parametrize("output", ["", "COMMIT published\n"])
def test_withdraw_refuses_published_or_gone_squash(fake, jj, output):
    fake.responses[PLACE] = (0, output, "")
    with pytest.raises(jj.JjError) as caught:
        fake.withdraw()
    assert str(caught.value) == "zone zone/app has no squash out to withdraw: ID"
    assert fake.calls == [("--version",), PLACE]
    assert fake.files[RECORD] == "ID\n"


def test_withdraw_propagates_unreadable_squash_identity(fake, jj, monkeypatch):
    failure = jj.JjError("unreadable placement")
    reads = []

    def read_place(*args, **kwargs):
        reads.append((args, kwargs))
        raise failure

    monkeypatch.setattr(jj, "_divergent", SimpleNamespace(_read_place=read_place))
    with pytest.raises(jj.JjError) as caught:
        fake.withdraw()
    assert caught.value is failure
    assert len(reads) == 1
    assert reads[0][0][:4] == ("zone_folder", "ID", "main", "settings.toml")
    assert reads[0][1] == {"retry": "squash-withdraw"}
    assert fake.calls == [("--version",)]
    assert fake.files[RECORD] == "ID\n"


def test_withdraw_refuses_open_folders_without_writing(fake, jj):
    fake.responses[OPEN] = (0, "folder1\nfolder2\n", "")
    with pytest.raises(jj.FoldersOpen) as caught:
        fake.withdraw()
    assert caught.value.folders == ("folder1", "folder2")
    assert fake.calls == [("--version",), PLACE, OPEN]
    assert fake.files[RECORD] == "ID\n"


def test_withdraw_with_work_abandons_and_returns_clean_squash(fake, jj):
    assert fake.withdraw() == jj.Squash("ID", "COMMIT", False)
    assert fake.calls == [
        ("--version",), PLACE, OPEN, WORK, ("abandon", "ID"),
        ("new", "zone/app"), CONFLICTS, ("unlink", RECORD),
    ]
    assert RECORD not in fake.files


def test_withdraw_behind_squash_still_withdraws(fake, jj):
    fake.responses[PLACE] = (0, "COMMIT behind\n", "")
    assert fake.withdraw() == jj.Squash("ID", "COMMIT", False)
    assert fake.calls == [
        ("--version",), PLACE, OPEN, WORK, ("abandon", "ID"),
        ("new", "zone/app"), CONFLICTS, ("unlink", RECORD),
    ]
    assert RECORD not in fake.files


def test_withdraw_without_work_moves_bookmark_before_abandon(fake, jj):
    fake.responses[WORK] = (0, "", "")
    assert fake.withdraw() == jj.Squash("ID", "COMMIT", False)
    assert fake.calls == [
        ("--version",), PLACE, OPEN, WORK,
        ("bookmark", "set", "zone/app", "-r", "main", "--allow-backwards"),
        ("abandon", "ID"), ("new", "zone/app"), CONFLICTS, ("unlink", RECORD),
    ]
    assert RECORD not in fake.files


def test_withdraw_reports_conflicted_moved_work(fake, jj):
    fake.responses[CONFLICTS] = (0, "COMMIT\n", "")
    assert fake.withdraw() == jj.Squash("ID", "COMMIT", True)
    assert fake.calls == [
        ("--version",), PLACE, OPEN, WORK, ("abandon", "ID"),
        ("new", "zone/app"), CONFLICTS, ("unlink", RECORD),
    ]
    assert RECORD not in fake.files


def test_withdraw_abandon_failure_keeps_record_and_does_not_make_change(fake, jj):
    fake.responses[("abandon", "ID")] = (7, "", "operation failed")
    with pytest.raises(jj.JjError):
        fake.withdraw()
    assert fake.calls == [("--version",), PLACE, OPEN, WORK, ("abandon", "ID")]
    assert fake.files[RECORD] == "ID\n"


def test_withdraw_takes_the_zone_lock_once(fake):
    fake.withdraw()
    assert fake.locks == [Path("R/.jj/codeteam-zit-zone%2Fapp.lock")]


@pytest.mark.parametrize("failed", [("new", "zone/app"), CONFLICTS])
def test_withdraw_keeps_record_when_a_later_jj_step_fails(fake, jj, failed):
    fake.responses[failed] = (7, "", "operation failed")
    with pytest.raises(jj.JjError):
        fake.withdraw()
    assert fake.calls[-1] == failed
    assert fake.files[RECORD] == "ID\n"


def test_withdraw_keeps_record_when_bookmark_set_fails(fake, jj):
    fake.responses[WORK] = (0, "", "")
    fake.responses[("bookmark", "set", "zone/app", "-r", "main", "--allow-backwards")] = (7, "", "operation failed")
    with pytest.raises(jj.JjError):
        fake.withdraw()
    assert fake.calls == [
        ("--version",), PLACE, OPEN, WORK,
        ("bookmark", "set", "zone/app", "-r", "main", "--allow-backwards"),
    ]
    assert fake.files[RECORD] == "ID\n"


@pytest.mark.parametrize("work", ["COMMIT\n", ""])
def test_withdraw_keep_receives_commit_once_before_any_jj_write(fake, jj, work):
    fake.responses[WORK] = (0, work, "")

    def keep(commit):
        fake.calls.append(("keep", commit))

    assert fake.withdraw(keep=keep) == jj.Squash("ID", "COMMIT", False)
    assert fake.calls.count(("keep", "COMMIT")) == 1
    keep_at = fake.calls.index(("keep", "COMMIT"))
    assert fake.calls.index(PLACE) < fake.calls.index(OPEN) < keep_at
    for index, call in enumerate(fake.calls):
        if call[0] in ("bookmark", "abandon", "new"):
            assert keep_at < index


@pytest.mark.parametrize("work", ["COMMIT\n", ""])
def test_withdraw_keep_failure_propagates_without_writes_or_record_removal(fake, work):
    fake.responses[WORK] = (0, work, "")
    failure = RuntimeError("cannot archive")
    kept = []

    def keep(commit):
        kept.append(commit)
        raise failure

    with pytest.raises(RuntimeError) as caught:
        fake.withdraw(keep=keep)
    assert caught.value is failure
    assert kept == ["COMMIT"]
    assert PLACE in fake.calls and OPEN in fake.calls
    assert not any(call[0] in ("bookmark", "abandon", "new") for call in fake.calls)
    assert fake.files[RECORD] == "ID\n"


def test_withdraw_keep_not_called_when_folders_open(fake, jj):
    fake.responses[OPEN] = (0, "folder1\n", "")
    kept = []
    with pytest.raises(jj.FoldersOpen):
        fake.withdraw(keep=kept.append)
    assert kept == []
    assert fake.calls == [("--version",), PLACE, OPEN]
    assert fake.files[RECORD] == "ID\n"


def test_withdraw_refuses_divergent_squash_before_writes_or_keep(fake, jj, monkeypatch):
    failure = jj.Divergent("ID", ["COMMIT1", "COMMIT2"], retry="squash-withdraw")
    reads = []

    def read_place(*args, **kwargs):
        reads.append((args, kwargs))
        raise failure

    monkeypatch.setattr(jj, "_divergent", SimpleNamespace(_read_place=read_place))
    kept = []
    with pytest.raises(jj.Divergent) as caught:
        fake.withdraw(keep=kept.append)
    assert caught.value is failure
    assert len(reads) == 1
    assert reads[0][0][:4] == ("zone_folder", "ID", "main", "settings.toml")
    assert reads[0][1] == {"retry": "squash-withdraw"}
    assert kept == []
    assert not any(call[0] in ("bookmark", "abandon", "new") for call in fake.calls)
    assert fake.files[RECORD] == "ID\n"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
