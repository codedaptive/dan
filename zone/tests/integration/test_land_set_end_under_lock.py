import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest

from dan.landing.checks.set_check import tool_check_set
from dan.landing.folders import checks
from dan.landing.folders.join import cmd_join
from dan.landing.folders.set_command import cmd_set
from dan.landing.land_files import SETS_FILE
from dan.landing.shared.records import save_record
from test_land_folders_ccwuji_join import _join_rebase_setup
from test_landing_sets_held import make_held_set_case, standin_ting


def test_cmd_set_end_waits_for_set_lock(tmp_path, monkeypatch):
    _, _, _, ports, team, _, _, _ = _join_rebase_setup(tmp_path, monkeypatch)
    path = team.dir / SETS_FILE
    save_record(ports, path, {"pair": {"named": "today", "members": [
        {"zone": "app", "wo": "R"}, {"zone": "web", "wo": "W"}]}})
    original = path.read_text()
    lock_path = team.dir / "v55-set-pair.lock"
    lock = ports.file_lock
    asked = Event()
    requests = []

    def observe_lock(path, **kwargs):
        if path == lock_path:
            requests.append(path)
            asked.set()
        return lock(path, **kwargs)

    with ThreadPoolExecutor(max_workers=1) as pool:
        with lock(lock_path):
            monkeypatch.setattr(ports, "file_lock", observe_lock)
            future = pool.submit(cmd_set, ports, team, SimpleNamespace(name="pair", end=True, members=[]))
            assert asked.wait(60)
            assert path.read_text() == original
        future.result()
    assert requests == [lock_path]
    assert "pair" not in json.loads(path.read_text())
    assert (team.dir / "sets/pair.retired.json").exists()


def test_cmd_join_carries_set_check_under_set_lock(tmp_path, monkeypatch, capsys):
    ports, team, git, _, _, _, wo, _ = make_held_set_case(
        tmp_path, monkeypatch, "set_replay", Path(__file__).resolve().parents[3] / "bin")
    standin_ting(tmp_path, ports)
    assert tool_check_set(ports, team, "pair") == 0
    zone = tmp_path / "zwt/app"
    (zone / "app").mkdir(exist_ok=True)
    (zone / "app/unrelated").write_text("unrelated\n")
    git(zone, "add", "app/unrelated")
    git(zone, "commit", "-m", "unrelated zone work")
    lock_path = team.dir / "v55-set-pair.lock"
    lock, append = ports.file_lock, checks.append_tool_check
    held = []
    appended_while_held = []

    @contextmanager
    def observe_lock(path, **kwargs):
        with lock(path, **kwargs):
            if path == lock_path:
                held.append(path)
            try:
                yield
            finally:
                if path == lock_path:
                    held.pop()

    def observe_append(ports, team, wo, row):
        appended_while_held.append(bool(held))
        return append(ports, team, wo, row)

    monkeypatch.setattr(ports, "file_lock", observe_lock)
    monkeypatch.setattr(checks, "append_tool_check", observe_append)
    capsys.readouterr()
    with pytest.raises(SystemExit) as stopped:
        cmd_join(ports, team, SimpleNamespace(wo=wo))
    assert stopped.value.code == 3
    assert "moved APP: rebased onto zone/app; tool-check carried" in capsys.readouterr().out
    assert appended_while_held == [True]


def test_cmd_join_refuses_set_added_before_zit_lock(tmp_path, monkeypatch, capsys):
    git, repo, _, ports, team, _, _, tip = _join_rebase_setup(tmp_path, monkeypatch)
    standin_ting(tmp_path, ports)
    git(repo, "branch", "zone/web", "main")
    zit_lock = ports.history.zit_lock
    added = []

    def add_set_before_lock(*args, **kwargs):
        if not added:
            save_record(ports, team.dir / SETS_FILE, {"pair": {"named": "today", "members": [
                {"zone": "app", "wo": "R"}, {"zone": "web", "wo": "W"}]}})
            added.append(True)
        return zit_lock(*args, **kwargs)

    monkeypatch.setattr(ports.history, "zit_lock", add_set_before_lock)
    capsys.readouterr()
    with pytest.raises(SystemExit) as stopped:
        cmd_join(ports, team, SimpleNamespace(wo="R"))
    assert added == [True]
    assert stopped.value.code == 3
    assert "refused R: the landing set changed before the join took its lock; nothing moved; join again" in capsys.readouterr().out
    assert git(repo, "rev-parse", "zone/app") == tip
