# codechi:test zut
import json
from pathlib import Path

import pytest

from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.adapters.team_memory_moot import MootTeamMemory
from dan.contracts.program.case_alias_files import CaseAliasFiles
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.team_memory import FakeTeamMemory
from dan.model.handoff import Handoff
from dan.model.team_memory_error import TeamMemoryError
from dan.program.team_memory import team_memory
from dan.contracts.program.moot_stand_in import MootStandIn


@pytest.mark.parametrize("leg", ["fake", "files", "moot"])
@pytest.mark.parametrize("seat", ["", ".", "..", "a/b"])
@pytest.mark.parametrize("operation", ["read", "write"])
def test_handoff_invalid_seat(leg, seat, operation):
    files = FakeFiles(Path("/team"), clock=FakeClock())
    stores = {
        "fake": FakeTeamMemory(),
        "files": TeamMemoryFiles(files, Path("/team"), now=lambda: 0),
        "moot": MootTeamMemory(MootStandIn(), "alpha", "product", FakeTeamMemory()),
    }
    error = None
    try:
        if operation == "read":
            stores[leg].handoff(seat)
        else:
            stores[leg].write_handoff(Handoff(seat, "2026-01-01T00:00:00Z", "text"))
    except TeamMemoryError as caught:
        error = caught
    assert isinstance(error, TeamMemoryError)


@pytest.mark.parametrize(("held", "variant"), [("A", "a"), ("a", "A")])
@pytest.mark.parametrize("operation", ["read", "write"])
def test_handoff_case_only_seat_refused(held, variant, operation):
    files = CaseAliasFiles()
    store = TeamMemoryFiles(files, Path("/team"), now=lambda: 0)
    store.write_handoff(Handoff(held, "2026-01-01T00:00:00Z", "Original"))
    folder = Path("/team/ledger/handoffs")
    held_path, variant_path = folder / f"{held}.md", folder / f"{variant}.md"
    assert files.exists(variant_path)
    assert files.same_file(held_path, variant_path)
    assert [name for name in files.list_folder(folder) if name.endswith(".md")] == [f"{held}.md"]
    assert files.read_bytes(held_path) == b"1970-01-01T00:00:00Z\nOriginal"
    files.payload_io.clear()
    error = None
    try:
        if operation == "read":
            store.handoff(variant)
        else:
            store.write_handoff(Handoff(variant, "2026-01-01T00:00:01Z", "Replacement"))
    except TeamMemoryError as caught:
        error = caught
    assert isinstance(error, TeamMemoryError)
    assert held in str(error)
    assert variant in str(error)
    assert files.payload_io == []
    assert [name for name in files.list_folder(folder) if name.endswith(".md")] == [f"{held}.md"]
    assert files.read_bytes(held_path) == b"1970-01-01T00:00:00Z\nOriginal"
    original = store.handoff(held)
    assert original is not None
    assert (original.seat, original.text) == (held, "Original")


@pytest.mark.parametrize("leg", ["fake", "files"])
def test_handoff_case_only_distinct_files(leg):
    files = FakeFiles(Path("/team"), clock=FakeClock())
    store = (FakeTeamMemory() if leg == "fake"
             else TeamMemoryFiles(files, Path("/team"), now=lambda: 0))
    store.write_handoff(Handoff("A", "2026-01-01T00:00:00Z", "Upper"))
    store.write_handoff(Handoff("a", "2026-01-01T00:00:01Z", "Lower"))
    for seat, text in (("A", "Upper"), ("a", "Lower")):
        result = store.handoff(seat)
        assert result is not None
        assert (result.seat, result.text) == (seat, text)
    if leg == "files":
        folder = Path("/team/ledger/handoffs")
        assert [name for name in files.list_folder(folder) if name.endswith(".md")] == ["A.md", "a.md"]
        assert files.read_bytes(folder / "A.md") == b"1970-01-01T00:00:00Z\nUpper"
        assert files.read_bytes(folder / "a.md") == b"1970-01-01T00:00:00Z\nLower"


@pytest.mark.parametrize("older_first", [False, True], ids=["no-exact-in-first-window", "older-exact-in-first-window"])
def test_handoff_search_overflow(older_first):
    net = MootStandIn()
    store = MootTeamMemory(net, "alpha", "alpha", FakeTeamMemory())
    if older_first:
        store.write_handoff(Handoff("A", "2026-01-01T00:00:00Z", "older"))
    for index in range(105):
        net.memories.append({"memory_id": f"noise-{index}", "subject": f"seat/alpha/A/handoff/noise-{index}",
                             "location": "noise", "content": "noise", "event_time": "2026-01-01T00:00:00Z",
                             "filed_at": "2026-01-01T00:00:00Z"})
    store.write_handoff(Handoff("A", "2026-01-01T00:00:00Z", "newest"))
    result = store.handoff("A")
    assert result is not None
    assert (result.seat, result.text) == ("A", "newest")


@pytest.mark.parametrize(("incomplete", "tool"), [
    ("search", "moot_memory_search"),
    ("get", "moot_memory_get"),
])
def test_handoff_incomplete_recall(incomplete, tool):
    net = MootStandIn()
    store = MootTeamMemory(net, "alpha", "alpha", FakeTeamMemory())
    key = "seat/alpha/A/handoff"
    if incomplete == "search":
        for index in range(500):
            net.memories.append({"memory_id": f"noise-{index}", "subject": f"{key}/noise-{index}",
                                 "location": "noise", "content": "noise", "event_time": "2026-01-01T00:00:00Z",
                                 "filed_at": "2026-01-01T00:00:00Z"})
    else:
        store.write_handoff(Handoff("A", "2026-01-01T00:00:00Z", "first"))
        store.write_handoff(Handoff("A", "2026-01-01T00:00:01Z", "second"))
        net.malformed["moot_memory_get"] = lambda data: {"memories": data["memories"][:1]}
    with pytest.raises(TeamMemoryError) as error:
        store.handoff("A")
    assert tool in str(error.value)
    assert key in str(error.value)


def test_program_handoff_team_isolation():
    net = MootStandIn()
    config = {"product": "shared-product", "memory": {"backend": "moot", "repo_url": "http://fixture"}}
    alpha = team_memory(config, "/fixture/alpha.toml", Path("/fixture/alpha"), Path("/fixture/home"), net=net)
    beta = team_memory(config, "/fixture/beta.toml", Path("/fixture/beta"), Path("/fixture/home"), net=net)
    alpha.write_handoff(Handoff("A", "2026-01-01T00:00:00Z", "alpha text"))
    beta.write_handoff(Handoff("A", "2026-01-01T00:00:00Z", "beta text"))
    for stored, team, text in zip(net.memories, ("alpha", "beta"), ("alpha text", "beta text")):
        key = f"seat/{team}/A/handoff"
        assert (stored["subject"], stored["location"]) == (key, key)
        assert stored["kind"] == "structured_json"
        assert json.loads(stored["content"]) == {"team": team, "text": text}
    assert alpha.handoff("A").text == "alpha text"
    assert beta.handoff("A").text == "beta text"


@pytest.mark.parametrize(("product", "subject", "content", "matching", "expected"), [
    ("product", "seat/product/A/handoff", '{"team":"alpha","text":"old product"}', False, None),
    ("alpha", "seat/alpha/A/handoff", "legacy collision", False, None),
    ("product", "seat/alpha/A/handoff", '{"text":"missing team"}', False, None),
    ("product", "seat/alpha/A/handoff", '{"team":"beta","text":"foreign"}', False, None),
    ("product", "seat/alpha/A/handoff", '{"team":"beta","text":"foreign"}', True, "qualified"),
], ids=["old-product", "legacy-collision", "missing-team", "foreign-team", "newer-foreign"])
def test_program_handoff_provenance(product, subject, content, matching, expected):
    net = MootStandIn()
    config = {"product": product, "memory": {"backend": "moot", "repo_url": "http://fixture"}}
    store = team_memory(config, "/fixture/alpha.toml", Path("/fixture/alpha"), Path("/fixture/home"), net=net)
    if matching:
        net.memories.append({"memory_id": "qualified", "subject": "seat/alpha/A/handoff",
                             "location": "seat/alpha/A/handoff", "content": '{"team":"alpha","text":"qualified"}',
                             "event_time": "2026-01-01T00:00:00Z", "filed_at": "2026-01-01T00:00:00Z"})
    old = {"memory_id": "old", "subject": subject, "location": subject, "content": content,
           "event_time": "2026-01-01T00:00:01Z", "filed_at": "2026-01-01T00:00:01Z"}
    net.memories.append(old)
    before = json.dumps(old, separators=(",", ":")).encode()
    result = store.handoff("A")
    assert (None if result is None else result.text) == expected
    assert json.dumps(next(m for m in net.memories if m["memory_id"] == "old"),
                      separators=(",", ":")).encode() == before
    store.write_handoff(Handoff("A", "2026-01-01T00:00:02Z", "fresh"))
    assert json.dumps(next(m for m in net.memories if m["memory_id"] == "old"),
                      separators=(",", ":")).encode() == before
