# codechi:test zut
import json
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.net import FakeNet
from dan.model.question_line import QuestionLine
from dan.model.question_record import QuestionRecord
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
    pytest.param("central", _FILES + 'folder = "/scratch/central"',
                 "[memory.central] backend", id="files-central-refused"),
    pytest.param("central", '[memory.central]\nbackend = "moot"\nurl = "http://central.invalid:8242"\n'
                 'folder = "/scratch/central"\n', "[memory.central] folder", id="moot-with-folder"),
    pytest.param("central", '[memory.central]\nbackend = "moot"\n', "[memory.central] url", id="moot-no-url"),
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
            central_memory("team-a", Path("/scratch/team"), machine,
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


def test_central_memory_moot_url():
    files = FakeFiles("/scratch", "/home/user", clock=FakeClock())
    machine = Path("/scratch/machine.toml")
    files.write_text(machine, '[memory.central]\nbackend = "moot"\nurl = "http://central.invalid:8242"\n')
    net = FakeNet(FakeClock())
    net.route("POST", "http://central.invalid:8242",
              b'{"result":{"structuredContent":{"data":{"estate_id":"scratch","facts":[]}}}}')
    memory = central_memory("team-a", Path("/scratch/team"), machine, repo_url=None, files=files, net=net)
    assert memory.milestone_status() is None
    assert [(method, url) for method, url, _, _, _ in net.requests] == [
        ("POST", "http://central.invalid:8242"), ("POST", "http://central.invalid:8242")]
    assert [json.loads(body)["params"]["name"] for _, _, body, _, _ in net.requests] == [
        "moot_estate_status", "moot_fact_search"]


@pytest.mark.parametrize("operation", ["ask", "close", "open_questions", "used", "stray_lines"])
def test_central_memory_questions(operation):
    files = FakeFiles("/scratch", "/home/user", clock=FakeClock())
    machine = Path("/scratch/machine.toml")
    team = Path("/scratch/team")
    files.write_text(machine, '[memory.central]\nbackend = "moot"\nurl = "http://central.invalid:8242"\n')
    net = FakeNet(FakeClock())
    memory = central_memory("team-a", team, machine, repo_url=None, files=files, net=net)
    question = QuestionRecord("q1", "2026-12-24", "A", "What next?")
    if operation not in ("ask", "close"):
        files.ensure_folder(team)
        files.write_text(team / "questions.md", QuestionLine.format(question) + "\n- malformed\n")
    before = {path: files.read_bytes(path) for path in files.walk_files("/")}
    if operation in ("ask", "close"):
        with pytest.raises(TeamMemoryError) as error:
            if operation == "ask":
                memory.ask(question)
            else:
                memory.close(question.id, "answered", "Done", "2026-12-24", "A")
        assert "central" in str(error.value)
        assert "questions.md" in str(error.value)
        assert not files.exists(team / "questions.md")
    elif operation == "open_questions":
        assert memory.open_questions() == []
    elif operation == "used":
        assert memory.used(question.id) is False
    else:
        assert memory.stray_lines() == []
    assert {path: files.read_bytes(path) for path in files.walk_files("/")} == before
    assert net.requests == []


@pytest.mark.parametrize("team,refused_name", [
    pytest.param("", "''", id="empty"),
    pytest.param("team a", "'team a'", id="space"),
    pytest.param("team\ta", "'team\\ta'", id="tab"),
    pytest.param("dan-2x", None, id="plain"),
])
def test_central_memory_team_name(team, refused_name):
    files = FakeFiles("/scratch", "/home/user", clock=FakeClock())
    machine = Path("/scratch/machine.toml")
    files.write_text(machine, '[memory.central]\nbackend = "moot"\nurl = "http://central.invalid:8242"\n')
    net = FakeNet(FakeClock())
    before = {path: files.read_bytes(path) for path in files.walk_files("/")}
    if refused_name is not None:
        with pytest.raises(TeamMemoryError) as error:
            central_memory(team, Path("/scratch/team"), machine, repo_url=None, files=files, net=net)
        assert refused_name in str(error.value)
        assert "central team" in str(error.value)
        assert net.requests == []
    else:
        assert central_memory(team, Path("/scratch/team"), machine, repo_url=None, files=files, net=net) is not None
        assert net.requests == []
    assert {path: files.read_bytes(path) for path in files.walk_files("/")} == before
