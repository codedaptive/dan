from pathlib import Path

import pytest

from dan.paths.env_name import env_name
from dan.zone.append_commit_record import append_commit_record
from dan.zone.guard_file import GUARD_FILE
from dan.zone.guards_lock import guards_lock
from dan.zone.widen_request import widen_request


@pytest.mark.parametrize("manifest, expected", [
    pytest.param("[land]\nlock_wait_deadline_s = 7\n", 7, id="set"),
    pytest.param("[land]\n", 1800, id="unset"),
])
def test_append_commit_record_bound(zone_ports, tmp_path, monkeypatch, manifest, expected):
    files = zone_ports.files
    root = tmp_path / "repo"
    files.ensure_folder(root / ".git")
    zone_ports.git.init(str(root))
    path = tmp_path / "team.toml"
    files.write_text(path, manifest)
    zone_ports.env[env_name("CODETEAM_MANIFEST")] = str(path)
    lock_path = root / ".git/zone-test-commits.jsonl"
    calls = []
    lock = files.lock

    def observe(path, **kwargs):
        if path == lock_path:
            calls.append(kwargs.get("timeout"))
        return lock(path, **kwargs)

    monkeypatch.setattr(files, "lock", observe)
    append_commit_record(root, "key", {"commit": "abc", "clean": True, "group": "unit",
                                       "result": "PASS", "time": 1}, ports=zone_ports)
    assert calls == [expected]


@pytest.mark.parametrize("manifest, expected", [
    pytest.param("[land]\nlock_wait_deadline_s = 7\n", 7, id="set"),
    pytest.param("[land]\n", 1800, id="unset"),
])
def test_guards_lock_bound(zone_ports, tmp_path, monkeypatch, manifest, expected):
    files = zone_ports.files
    root = tmp_path / "repo"
    files.ensure_folder(root / ".git")
    zone_ports.git.init(str(root))
    path = tmp_path / "team.toml"
    files.write_text(path, manifest)
    zone_ports.env[env_name("CODETEAM_MANIFEST")] = str(path)
    lock_path = root / ".git" / f"{GUARD_FILE}.lock"
    calls = []
    lock = files.lock

    def observe(path, **kwargs):
        if path == lock_path:
            calls.append(kwargs.get("timeout"))
        return lock(path, **kwargs)

    monkeypatch.setattr(files, "lock", observe)
    with guards_lock(root, ports=zone_ports):
        pass
    assert calls == [expected]


@pytest.mark.parametrize("manifest, expected", [
    pytest.param("[land]\nlock_wait_deadline_s = 7\n", 7, id="set"),
    pytest.param("[land]\n", 1800, id="unset"),
])
def test_widen_request_bound(zone_ports, tmp_path, monkeypatch, manifest, expected):
    files = zone_ports.files
    root = tmp_path / "team/wo/z/request"
    gitdir = tmp_path / "gitdirs/request"
    land = tmp_path / "team/land/wo/request.json"
    files.ensure_folder(root)
    files.ensure_folder(gitdir)
    files.ensure_folder(land.parent)
    files.write_text(root / ".git", f"gitdir: {gitdir}\n")
    files.write_text(land, "{}")
    path = tmp_path / "team.toml"
    files.write_text(path, manifest)
    zone_ports.env[env_name("CODETEAM_MANIFEST")] = str(path)
    lock_path = gitdir / "codeteam-widen.json.lock"
    calls = []
    lock = files.lock

    def observe(path, **kwargs):
        if Path(path) == lock_path:
            calls.append(kwargs.get("timeout"))
        return lock(path, **kwargs)

    monkeypatch.setattr(files, "lock", observe)
    widen_request(root, zone_ports.env, ports=zone_ports)
    assert calls == [expected]
