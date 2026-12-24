# codechi:test zut
import json
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.net import FakeNet
from dan.model.decision import Decision
from dan.model.team_memory_error import TeamMemoryError
from dan.program.team_memory import central_memory, memory_policy


_FILES = '[memory.central]\nbackend = "files"\n'
_POLICY = '[memory.policy]\ncatalog = "/scratch/catalog"\n'


@pytest.mark.parametrize("scope,config,key", [
    pytest.param("central", None, "[memory.central]", id="missing-machine"),
    pytest.param("policy", None, "[memory.policy]", id="missing-machine-policy"),
    pytest.param("central", "[broken", "[memory.central]", id="broken-machine"),
    pytest.param("policy", "[broken", "[memory.policy]", id="broken-machine-policy"),
    pytest.param("central", _POLICY, "[memory.central]", id="missing-central"),
    pytest.param("policy", _FILES, "[memory.policy]", id="missing-policy"),
    pytest.param("policy", "[memory.policy]", "[memory.policy] catalog", id="missing-catalog"),
    pytest.param("policy", '[memory.policy]\ncatalog = "catalog"', "[memory.policy] catalog", id="relative-catalog"),
    pytest.param("central", _FILES + 'folder = "/home/user"', "[memory.central] folder", id="home"),
    pytest.param("central", _FILES + 'folder = "/home/user/x"', "[memory.central] folder", id="under-home"),
    pytest.param("central", _FILES + 'folder = "/home/user/workers/t/central"', "[memory.central] folder",
                 id="under-workers"),
    pytest.param("central", '[memory.central]\nbackend = "moot"\nurl = "http://127.0.0.1:8250"\n',
                 "[memory.central] url", id="central-equals-repo-url"),
])
def test_machine_configuration(scope, config, key):
    files = FakeFiles("/scratch", "/home/user", clock=FakeClock())
    machine = Path("/scratch/machine.toml")
    if config is not None:
        files.write_text(machine, config)
    before = {path: files.read_bytes(path) for path in files.walk_files("/")}
    with pytest.raises(TeamMemoryError) as error:
        if scope == "policy":
            memory_policy("dan-2x", machine, files=files)
        else:
            central_memory("team-a", Path("/scratch/team"), Path("/home/user"), machine,
                           repo_url=" http://127.0.0.1:8250/ ", files=files, net=FakeNet(FakeClock()))
    assert str(machine) in str(error.value)
    assert key in str(error.value)
    assert {path: files.read_bytes(path) for path in files.walk_files("/")} == before


def test_memory_policy():
    files = FakeFiles("/scratch/catalog/products/dan-2x", "/home/user", clock=FakeClock())
    machine = Path("/scratch/machine.toml")
    files.write_text(machine, _POLICY)
    files.write_text("/scratch/catalog/products/dan-2x/memory-access.toml",
                     '[memory-access.spec-guard]\nrepo = "read-write"\n'
                     '[memory-access.spec-guard-check]\nrepo = "none"\n')
    assert memory_policy("dan-2x", machine, files=files).memory_access()["spec-guard"]["repo"] == "read-write"


@pytest.mark.parametrize("folder", ["/scratch/central", "/home/user/devlop/team-x/central"], ids=["scratch", "devlop"])
def test_central_memory_files_store(folder):
    files = FakeFiles("/scratch", "/home/user", clock=FakeClock())
    machine = Path("/scratch/machine.toml")
    files.write_text(machine, _FILES + f'folder = "{folder}"\n')
    memory = central_memory("team-unique", Path("/scratch/team"), Path("/home/user"), machine,
                            repo_url=None, files=files)
    memory.decide(Decision("Plan", "2026-01-01", "A", "Proceed"))
    lines = files.read_text(Path(folder) / "decisions.md").splitlines()
    assert lines == ["- team-unique | Plan | 2026-01-01 | A | Proceed"]


@pytest.mark.parametrize("team", ["a/b", "../x", "..", ".", "a | b", "a\nb", ""],
                         ids=["slash", "parent", "dotdot", "dot", "pipe", "newline", "empty"])
def test_central_memory_refuses_team_name(team):
    files = FakeFiles("/scratch", "/home/user", clock=FakeClock())
    machine = Path("/scratch/machine.toml")
    files.write_text(machine, _FILES + 'folder = "/scratch/central"\n')
    before = {path: files.read_bytes(path) for path in files.walk_files("/")}
    with pytest.raises(TeamMemoryError) as error:
        central_memory(team, Path("/scratch/team"), Path("/home/user"), machine, repo_url=None, files=files)
    assert str(error.value) == f"invalid central team {team!r}"
    assert {path: files.read_bytes(path) for path in files.walk_files("/")} == before


def test_central_memory_moot_url():
    files = FakeFiles("/scratch", "/home/user", clock=FakeClock())
    machine = Path("/scratch/machine.toml")
    files.write_text(machine, '[memory.central]\nbackend = "moot"\nurl = "http://central.invalid:8242"\n')
    net = FakeNet(FakeClock())
    net.route("POST", "http://central.invalid:8242",
              b'{"result":{"structuredContent":{"data":{"estate_id":"scratch","facts":[]}}}}')
    memory = central_memory("team-a", Path("/scratch/team"),
                            Path("/home/user"), machine, repo_url=None, files=files, net=net)
    assert memory.milestone_status() is None
    assert [(method, url) for method, url, _, _, _ in net.requests] == [
        ("POST", "http://central.invalid:8242"), ("POST", "http://central.invalid:8242")]
    assert [json.loads(body)["params"]["name"] for _, _, body, _, _ in net.requests] == [
        "moot_estate_status", "moot_fact_search"]
