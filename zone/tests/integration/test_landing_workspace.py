# codechi:test zit
"""The prepare digest, temporary environment and landing lock use the same file and process contracts."""

import errno
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.failures.parse_fault_line import parse_fault_line
from dan.paths.fault_log import fault_log_path
from dan.testing.landing_folders import folder_case
from dan.landing.landing import workspace
from dan.landing.landing.lock_refused import LockRefused
from dan.landing.shared.cache import clean_dirs
from dan.landing.shared.commands import WARM_DIRS
from dan.landing.wo_trees.links import warm_clone
from dan.model.errors import FileError, ManifestError
from dan.model.process import Result
from dan.testing.landing_folders import memory

ABC_DIGEST = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad\n"
TREE = Path("/tree")
MARK = Path("/gitdir/codeteam-prepared")
LOCK = Path("/gitdir/codeteam-prepare.lock")


@pytest.fixture
def setup(monkeypatch):
    ports = memory()
    cfg = {"prepare": "install", "prepare_key": "lock"}
    team = SimpleNamespace(c=cfg.get)
    out = Mock(return_value="/gitdir")
    monkeypatch.setattr(workspace, "out", out)
    monkeypatch.setattr(workspace, "team_env", Mock(return_value={"TEST": "1"}))
    ports.proc.programs["/bin/sh"] = lambda invocation: (0, Result(0))
    return ports, cfg, team, out


def test_no_prepare_does_not_touch_tree(setup, monkeypatch):
    ports, cfg, team, out = setup
    cfg["prepare"] = ""
    monkeypatch.setattr(workspace, "Path", Mock(side_effect=AssertionError("path touched")))
    workspace.prepare(ports, team, TREE)
    out.assert_not_called()
    assert not ports.proc.processes and not ports.files.exists(LOCK)


@pytest.mark.parametrize(
    "mark, key, lock, ran, expected",
    [
        pytest.param(None, True, None, True, "none\n", id="first-run-marks-git-dir"),
        pytest.param(None, False, None, True, "none\n", id="absent-default-key"),
        pytest.param("none\n", True, None, False, "none\n", id="same-digest-skips"),
        pytest.param("none\n", True, b"abc", True, ABC_DIGEST, id="changed-digest-reruns"),
    ],
)
def test_git_dir_mark(setup, mark, key, lock, ran, expected):
    ports, cfg, team, out = setup
    if mark:
        ports.files.write_text(MARK, mark)
    if not key:
        del cfg["prepare_key"]
    if lock:
        ports.files.write(TREE / "lock", lock)
    workspace.prepare(ports, team, TREE)
    out.assert_called_once_with(ports, TREE, "rev-parse", "--path-format=absolute", "--git-dir")
    assert len(ports.proc.processes) == int(ran)
    assert ports.files.read_text(MARK) == expected


def test_failure_reports_tail_and_does_not_write_mark(setup, capsys):
    ports, cfg, team, out = setup
    ports.proc.programs["/bin/sh"] = lambda invocation: (0, Result(7, b"x" * 510, b"TAIL  "))
    with pytest.raises(SystemExit) as exc:
        workspace.prepare(ports, team, TREE)
    assert exc.value.code == 1
    assert capsys.readouterr().err == "prepare failed in /tree: " + "x" * 496 + "TAIL\n"
    assert not ports.files.exists(MARK)


def test_exclusive_lock_covers_mark_check_run_and_write(setup, monkeypatch):
    ports, cfg, team, out = setup
    events = []
    exists, write = ports.files.exists, ports.files.write_text

    def observe(event):
        assert ports.files.lock(LOCK, timeout=0, create=False) is None
        events.append(event)

    def check(path):
        if path == MARK:
            observe("check")
        return exists(path)

    def install(command):
        observe("run")
        assert command.argv == ("/bin/sh", "-c", "install")
        assert command.env == {"TEST": "1"}
        return 0, Result(0)

    monkeypatch.setattr(ports.files, "exists", check)
    monkeypatch.setattr(ports.files, "write_text", lambda *args: observe("write") or write(*args))
    ports.proc.programs["/bin/sh"] = install
    workspace.prepare(ports, team, TREE)
    assert events == ["check", "run", "write"]
    assert ports.files.info(LOCK).mode == 0o644
    token = ports.files.lock(LOCK, timeout=0, create=False)
    assert token is not None
    ports.files.unlock(token)


@pytest.mark.parametrize(
    "case, deadline",
    [
        pytest.param("normal", 5, id="normal"),
        pytest.param("exception", 5, id="exception"),
        pytest.param("held-past-deadline", 5, id="held-past-deadline"),
        pytest.param("held-invalid-json", 5, id="held-invalid-json"),
        pytest.param("held-read-fails", 5, id="held-read-fails"),
        pytest.param("other-errno", 5, id="other-errno"),
        pytest.param("non-number-refused", "30m", id="non-number-refused"),
    ],
)
def test_lock_closes(case, deadline, capsys, monkeypatch):
    ports = memory()
    ports.home = Path("/home")
    ports.pid = 101
    land = {"lock_wait_deadline_s": deadline}
    team = SimpleNamespace(dir=TREE, m={"land": land})
    log = fault_log_path(ports.home)
    if case == "non-number-refused":
        with pytest.raises(ManifestError):
            with workspace.Lock(ports, team):
                pass
        token = ports.files.lock(TREE / "lock", timeout=0)
        assert token is not None
        ports.files.unlock(token)
        return
    if case.startswith("held-"):
        holder_ports = SimpleNamespace(**(vars(ports) | {"pid": 4242}))
        with workspace.Lock(holder_ports, team):
            if case == "held-invalid-json":
                ports.files.write_text(TREE / "lock", "not json")
            if case == "held-read-fails":
                error = FileError(errno.EACCES, "permission denied")
                read = ports.files.read_text
                def read_holder(path, **kwargs):
                    if path == TREE / "lock":
                        raise error
                    return read(path, **kwargs)

                monkeypatch.setattr(ports.files, "read_text", read_holder)
                with pytest.raises(FileError) as exc:
                    try:
                        with workspace.Lock(ports, team):
                            pytest.fail("lock acquired")
                    except SystemExit:
                        pytest.fail("holder read failure was swallowed")
                assert exc.value is error
            else:
                with pytest.raises(LockRefused) as exc:
                    with workspace.Lock(ports, team):
                        pytest.fail("lock acquired")
                assert exc.value.code == 5
                line = capsys.readouterr().err
                assert str(TREE / "lock") in line and "5 s" in line
                assert ("pid 4242" if case == "held-past-deadline" else "an unknown holder") in line
            lines = ports.files.read_text(log).splitlines()
            assert len(lines) == 1
            record = parse_fault_line(lines[0])
            assert record is not None
            folder = f"{TREE / 'lock'} pid 4242" if case == "held-past-deadline" else str(TREE / "lock")
            assert (record.tool, record.reason, record.folder) == ("ccdan", "lock-wait", folder)
            assert record.minutes_lost == pytest.approx(5 / 60)
        token = ports.files.lock(TREE / "lock", timeout=0)
        assert token is not None
        ports.files.unlock(token)
        return
    if case == "other-errno":
        error = FileError(errno.EACCES, "permission denied")
        monkeypatch.setattr(ports.files, "lock", Mock(side_effect=error))
    try:
        with workspace.Lock(ports, team):
            assert case != "other-errno"
            assert ports.files.lock(TREE / "lock", timeout=0) is None
            if case == "exception":
                raise RuntimeError("boom")
    except RuntimeError as exc:
        assert case == "exception" and str(exc) == "boom"
    except FileError as exc:
        if case != "other-errno":
            raise
        assert exc is error and exc.errno == errno.EACCES
    else:
        assert case == "normal"
    assert not ports.files.exists(log)
    if case == "other-errno":
        assert capsys.readouterr().err == ""
        monkeypatch.undo()
    token = ports.files.lock(TREE / "lock", timeout=0)
    assert token is not None
    ports.files.unlock(token)


def test_clean_dirs_reads_zone_makefile():
    ports = memory()
    ports.files.write_text("/repo/zone/zone.mk", "OTHER = ignored\nCLEAN_DIRS ?= dist cargo-target\nMORE = ignored\n")
    assert clean_dirs(ports) == ("dist", "cargo-target")


@pytest.mark.parametrize("tier,expected", [(None, "rit"), ("zit", "zit")])
def test_team_environment(tier, expected):
    ports = memory()
    team = SimpleNamespace(
        root=TREE,
        manifest=TREE / "team.toml",
        cfg={},
        m={"env": {"CARGO_INCREMENTAL": "1", "A": "{root}/moot/current", "B": "{home}/x", "C": "~/y", "TMPDIR": "/tmp/", "TIER": "manifest"}},
    )
    env = workspace.team_env(ports, team, **({"tier": tier} if tier else {}))
    assert env["TIER"] == expected
    assert env["CARGO_INCREMENTAL"] == "0"
    assert [env[k] for k in "ABC"] == ["/tree/moot/current", "/tree/team/x", "/home/user/y"]
    assert not ports.files.exists("/tree/tmp") and not ports.proc.processes


def test_make_cache_key_distinguishes_tiers(tmp_path):
    ports = memory()
    ports.here = Path(__file__).resolve().parents[3] / "bin"
    ports.environment = lambda: dict(os.environ)
    team = SimpleNamespace(root=TREE, manifest=TREE / "team.toml", m={"env": {"TMPDIR": str(tmp_path)}})
    makefile = tmp_path / "Makefile"
    makefile.write_text("show-tier:\n\t@printf '%s\\n%s\\n' '$(TIER)' '$(ZONE_TEST_ONE_KEY)'\n")
    outputs = [subprocess.check_output(["make", "-s", "-f", str(makefile), "-f", str(ports.here.parent / "zone/zone.mk"),
                                        "show-tier", "DIR=tests/unit"], cwd=tmp_path, text=True,
                                       env=workspace.team_env(ports, team, tier=tier) | {"ZONE_TEST_KEY_VARS": "TIER"}).splitlines()
               for tier in ("zit", "rit")]
    assert [output[0] for output in outputs] == ["zit", "rit"]
    assert "env:TIER=zit" in outputs[0][1] and "env:TIER=rit" in outputs[1][1]
    assert outputs[0][1] != outputs[1][1]


def test_target_is_not_cloned_and_cargo_target_is():
    ports = memory()
    for name in ("target", "cargo-target", ".build"):
        ports.files.ensure_folder(TREE / name)
    ports.source_mtimes = Mock()
    ports.proc.programs["cp"] = lambda request: (0, Result(0))
    warm_clone(ports, TREE, "/dest")
    assert [Path(p.invocation.argv[-1]).name for p in ports.proc.processes.values()] == ["cargo-target", ".build"]
    ports.source_mtimes.assert_called_once_with(TREE, "/dest")


@pytest.mark.parametrize("explicit,cfg,window", [({}, {}, "600"), ({}, {"hang_min": 7}, "420"),
                                                   ({"CODETEAM_HANG_WINDOW": "2"}, {"hang_min": 7}, "2")])
def test_hang_window_respects_explicit_environment(explicit, cfg, window):
    ports = folder_case(here=Path("/repo/bin"))
    team = RequestTeam(ports, TREE)
    team.m = {"land": cfg, "env": explicit | {"CODETEAM_HANG_CPU_PCT": "4", "TMPDIR": "/tmp/"}}
    env = workspace.team_env(ports, team, "integration")
    assert (env.get("CODETEAM_HANG_WINDOW"), env.get("CODETEAM_HANG_CPU_PCT")) == (window, "4")
    assert "CODETEAM_HANG_MIN" not in env and env.get("CODETEAM_TEST_GROUP") == "integration"
