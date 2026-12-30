# codechi:test zut
import pytest

from dan.fakes.team_memory import FakeTeamMemory
from dan.model.handoff import Handoff
from dan.runtime.init.carry_handoffs import carry_handoffs


@pytest.mark.parametrize(
    "case, expected",
    [
        pytest.param("copy", Handoff("Orc", "2026-12-27T10:00:00Z", "Old handoff\n\nNext step.\n"), id="copy"),
        pytest.param("second-init", Handoff("Orc", "2026-12-27T10:00:00Z", "Old handoff\n\nNext step.\n"), id="second-init"),
        pytest.param("skip-existing", Handoff("Orc", "2026-01-01T00:00:00Z", "new text"), id="skip-existing"),
        pytest.param("missing-source", None, id="missing-source"),
        pytest.param("store-error", None, id="store-error"),
    ],
)
def test_carry_handoffs(case, expected, tmp_path, shared_files, monkeypatch):
    source = tmp_path / "design" / "Orc" / "ledger" / "reports" / "handoff.md"
    memory = FakeTeamMemory(central=case == "store-error")
    say = []
    warn = []
    if case != "missing-source":
        shared_files.ensure_folder(source.parent)
        shared_files.write_text(source, "Old handoff\n\nNext step.\n")
    if case == "skip-existing":
        memory.write_handoff(Handoff("Orc", "2026-01-01T00:00:00Z", "new text"))
    if case == "second-init":
        carry_handoffs(
            shared_files, lambda: memory, {"Orc": source}, "2026-12-27T10:00:00Z", say.append, warn.append,
            lambda seat: None,
        )
        assert memory.handoff("Orc") == expected
        assert say == [f"handoff carried: Orc: {source}"]
        assert warn == []
        say.clear()
        shared_files.write_text(source, "Changed handoff\n")
        reads = []
        for method in ("read_text", "read_bytes"):
            original = getattr(shared_files, method)

            def tracked(path, *args, _original=original, **kwargs):
                if path == source:
                    reads.append(path)
                return _original(path, *args, **kwargs)

            monkeypatch.setattr(shared_files, method, tracked)

    result = carry_handoffs(
        shared_files, lambda: memory, {"Orc": source}, "2026-12-27T10:00:00Z", say.append, warn.append,
        lambda seat: None,
    )

    assert result is None
    if case == "second-init":
        assert reads == []
    if case != "store-error":
        assert memory.handoff("Orc") == expected
    if case == "copy":
        assert say == [f"handoff carried: Orc: {source}"]
        assert shared_files.read_bytes(source) == b"Old handoff\n\nNext step.\n"
    else:
        assert say == []
    if case == "store-error":
        assert warn == ["handoff not carried: Orc: central memory holds no handoffs"]
        assert shared_files.read_text(source) == "Old handoff\n\nNext step.\n"
    else:
        assert warn == []


@pytest.mark.parametrize(
    "reasons, expected",
    [
        pytest.param(
            {"App": "cannot read [memory.policy] in /m/machine.toml"},
            "handoff not readable: App: cannot read [memory.policy] in /m/machine.toml",
            id="one-unreadable",
        ),
        pytest.param(
            {"Orc": "Orc denied", "App": "App denied"},
            "handoff not readable: Orc: Orc denied\nhandoff not readable: App: App denied",
            id="multiple-unreadable",
        ),
    ],
)
def test_carry_handoffs_refuses_unreadable(reasons, expected, tmp_path, shared_files):
    sources = {seat: tmp_path / seat for seat in ("Orc", "Missing", "App")}
    for seat in ("Orc", "App"):
        shared_files.write_text(sources[seat], f"{seat} handoff\n")
    memory = FakeTeamMemory()
    asked, say, warn = [], [], []

    with pytest.raises(SystemExit) as exc:
        carry_handoffs(
            shared_files, lambda: memory, sources, "2026-12-27T10:00:00Z", say.append, warn.append,
            lambda seat: asked.append(seat) or reasons.get(seat),
        )

    assert str(exc.value) == expected
    assert asked == ["Orc", "App"]
    assert memory.handoff("Orc") is None
    assert memory.handoff("App") is None
    assert say == []
    assert warn == []
