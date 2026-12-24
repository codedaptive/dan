# codechi:test zit
import json
from threading import Event, Thread

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.adapters.team_memory_moot import MootTeamMemory
from dan.fakes.clock import FakeClock
from dan.fakes.net import FakeNet
from dan.model.team_memory_error import TeamMemoryError
from dan.program.team_memory import team_memory

_REPO_URL = "http://127.0.0.1:8251"


@pytest.mark.parametrize(
    ("record", "expected_type", "expected_bytes"),
    [
        ("installed", MootTeamMemory, b"moot\n"),
        ("absent", TeamMemoryFiles, b"files\n"),
        ("directory", TeamMemoryFiles, b"files\n"),
    ],
    ids=["plugin-installed", "plugin-removed", "unreadable-record"],
)
def test_integration_team_memory_first_pick_persists(tmp_path, record, expected_type, expected_bytes):
    team_home = tmp_path / "team"
    user_home = tmp_path / "user"
    plugin = user_home / ".claude" / "plugins" / "installed_plugins.json"
    plugin.parent.mkdir(parents=True)
    if record == "installed":
        plugin.write_text(json.dumps({"plugins": {"mootx01@marketplace": []}}))
    elif record == "directory":
        plugin.mkdir()
    backend = team_home / "ledger" / "memory-backend"

    manifest = {"memory": {"repo_url": _REPO_URL}}
    first = team_memory(manifest, "manifest.toml", team_home, user_home, net=FakeNet(FakeClock()))
    assert isinstance(first, expected_type)
    assert backend.read_bytes() == expected_bytes

    if record == "installed":
        plugin.unlink()
    else:
        if record == "directory":
            plugin.rmdir()
        plugin.write_text(json.dumps({"plugins": {"mootx01@marketplace": []}}))
    second = team_memory(manifest, "manifest.toml", team_home, user_home, net=FakeNet(FakeClock()))
    assert isinstance(second, expected_type)
    assert backend.read_bytes() == expected_bytes


@pytest.mark.parametrize(
    ("manifest", "existing", "plugin_present", "expected_type", "expected_bytes"),
    [
        ({"memory": {"backend": "files"}}, b"moot\n", False, TeamMemoryFiles, b"moot\n"),
        ({"memory": {"backend": "moot", "repo_url": _REPO_URL}}, None, False, MootTeamMemory, None),
        ({}, b"files\n", True, TeamMemoryFiles, b"files\n"),
    ],
    ids=["key-beats-file", "key-does-not-create-file", "existing-file-beats-plugin"],
)
def test_integration_team_memory_existing_choice(tmp_path, manifest, existing, plugin_present, expected_type, expected_bytes):
    team_home = tmp_path / "team"
    user_home = tmp_path / "user"
    backend = team_home / "ledger" / "memory-backend"
    if existing is not None:
        backend.parent.mkdir(parents=True)
        backend.write_bytes(existing)
    if plugin_present:
        plugin = user_home / ".claude" / "plugins" / "installed_plugins.json"
        plugin.parent.mkdir(parents=True)
        plugin.write_text(json.dumps({"plugins": {"mootx01@marketplace": []}}))

    memory = team_memory(manifest, "manifest.toml", team_home, user_home, net=FakeNet(FakeClock()))
    assert isinstance(memory, expected_type)
    if expected_bytes is None:
        assert not backend.exists()
    else:
        assert backend.read_bytes() == expected_bytes


@pytest.mark.parametrize(
    ("manifest", "expected"),
    [
        ({"memory": {"backend": "moot", "repo_url": _REPO_URL}, "product": "alpha"}, "decision alpha"),
        ({"memory": {"backend": "moot", "repo_url": _REPO_URL}}, "decision beta"),
    ],
    ids=["product-wins", "stem-fallback"],
)
def test_integration_team_memory_moot_team_name(tmp_path, manifest, expected):
    net = FakeNet(FakeClock())
    response = {"result": {"structuredContent": {"data": {"estate_id": "estate-123", "facts": []}}}}
    net.route("POST", _REPO_URL, json.dumps(response).encode())

    memory = team_memory(manifest, "/some/dir/beta.toml", tmp_path / "team", tmp_path / "user", net=net)
    memory.decisions()
    assert net.requests[1][1] == _REPO_URL
    request = json.loads(net.requests[1][2])["params"]
    assert request["name"] == "moot_fact_search"
    assert request["arguments"]["query"] == expected


def test_integration_team_memory_concurrent_creation(tmp_path, monkeypatch):
    lock_attempted = Event()

    class SignallingFiles(LocalFiles):
        def lock(self, path, **kw):
            if path.name == "memory-backend.lock":
                lock_attempted.set()
            return super().lock(path, **kw)

    monkeypatch.setattr("dan.program.team_memory.LocalFiles", SignallingFiles)
    team_home = tmp_path / "team"
    user_home = tmp_path / "user"
    plugin = user_home / ".claude" / "plugins" / "installed_plugins.json"
    plugin.parent.mkdir(parents=True)
    plugin.write_text(json.dumps({"plugins": {"mootx01@marketplace": []}}))
    backend = team_home / "ledger" / "memory-backend"
    backend.parent.mkdir(parents=True)
    files = LocalFiles()
    token = files.lock(backend.with_name("memory-backend.lock"))
    assert token is not None
    result = []
    manifest = {"memory": {"repo_url": _REPO_URL}}
    thread = Thread(target=lambda: result.append(team_memory(manifest, "manifest.toml", team_home, user_home)),
                    daemon=True)
    try:
        thread.start()
        assert lock_attempted.wait(timeout=10)
        backend.write_bytes(b"files\n")
    finally:
        files.unlock(token)
    thread.join(timeout=10)
    assert not thread.is_alive()
    assert len(result) == 1
    assert isinstance(result[0], TeamMemoryFiles)
    assert backend.read_bytes() == b"files\n"


def test_integration_team_memory_moot_without_repo_url(tmp_path):
    net = FakeNet(FakeClock())
    manifest = tmp_path / "team.toml"
    with pytest.raises(TeamMemoryError) as error:
        team_memory({"memory": {"backend": "moot"}}, str(manifest), tmp_path / "team", tmp_path / "user", net=net)
    assert "[memory] repo_url" in str(error.value)
    assert str(manifest) in str(error.value)
    assert not net.requests
    assert not list(tmp_path.iterdir())
