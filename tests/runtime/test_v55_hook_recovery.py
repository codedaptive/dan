# codechi:test zut
from types import SimpleNamespace

import pytest

ENTRIES = ("agents", "skills", "rules", "hooks", "commands", "settings.json")
NAMES = (*ENTRIES, "agent-memory")


def snapshot(files, path):
    if files.is_link(path):
        return ("link", files.link_target(path))
    if files.is_dir(path):
        return {name: snapshot(files, path / name) for name in files.list_folder(path)}
    return files.read_text(path) if files.exists(path) else None


@pytest.fixture
def zone(shared_files, tmp_path):
    from dan.fakes.proc import FakeProc
    from dan.ports.session import WorktreePorts

    ports = WorktreePorts(files=shared_files, proc=FakeProc(shared_files.clock, files=shared_files))
    launch, claude, memory = tmp_path / "zwt/app", tmp_path / "team/claude", tmp_path / "ledger/app/memory"
    unrelated = tmp_path / "unrelated"
    for path in (launch, memory, unrelated, *(claude / name for name in ENTRIES[:-1])):
        shared_files.ensure_folder(path)
    shared_files.write_text(claude / "settings.json", "{}\n")
    shared_files.write_text(unrelated / "keep", "keep\n")
    sources = {name: claude / name for name in ENTRIES} | {"agent-memory": memory}
    return SimpleNamespace(
        ports=ports, launch=launch, claude=claude, memory=memory, unrelated=unrelated, sources=sources
    )


@pytest.mark.parametrize("managed,missing,occupied", [
    (False, NAMES, {}),
    (True, ("hooks",), {}),
    (True, ("hooks",), {"agents": "link", "skills": "link", "rules": "folder",
                        "settings.json": "dangling", "agent-memory": "link"}),
    (True, (), {"hooks": "link"}),
    (True, (), {"hooks": "dangling"}),
    (True, (), {"hooks": "folder"}),
    (True, (), {"hooks": "file"}),
], ids=["missing-claude", "managed-missing-hooks", "missing-hooks-beside-occupied", "hooks-unrelated-link",
        "hooks-dangling-link", "hooks-real-folder", "hooks-real-file"])
def test_provision_claude_refresh_only(shared_files, zone, managed, missing, occupied):
    from dan.runtime.recover_zone_claude import recover_zone_claude

    folder = zone.launch / ".claude"
    if managed:
        shared_files.ensure_folder(folder)
        shared_files.write_text(folder / ".gitignore", "*\n")
        shared_files.write_text(folder / "notes.md", "local notes\n")
        shared_files.symlink(folder / "private", zone.unrelated)
        for name in NAMES:
            kind = occupied.get(name)
            if kind == "link":
                shared_files.symlink(folder / name, zone.unrelated)
            elif kind == "dangling":
                shared_files.symlink(folder / name, zone.unrelated.parent / "gone")
            elif kind == "folder":
                shared_files.ensure_folder(folder / name)
                shared_files.write_text(folder / name / "local.md", "local\n")
            elif kind == "file":
                shared_files.write_text(folder / name, "local\n")
            elif name not in missing:
                shared_files.symlink(folder / name, zone.sources[name])
    expected = snapshot(shared_files, folder) if managed else {".gitignore": "*\n"}
    expected |= {name: ("link", str(zone.sources[name])) for name in missing}
    unrelated = snapshot(shared_files, zone.unrelated)

    def refresh():
        return recover_zone_claude(zone.ports, zone.launch, zone.claude, zone.memory)

    assert refresh() is bool(missing)
    assert snapshot(shared_files, folder) == expected
    assert refresh() is False
    assert snapshot(shared_files, folder) == expected
    assert snapshot(shared_files, zone.unrelated) == unrelated
    assert not shared_files.exists(zone.unrelated.parent / "gone")


@pytest.mark.parametrize("dangling", [False, True], ids=["managed-target", "dangling"])
def test_provision_claude_refresh_only_linked_folder(shared_files, zone, dangling):
    from dan.runtime.recover_zone_claude import recover_zone_claude

    folder = zone.launch / ".claude"
    target = zone.unrelated.parent / "gone" if dangling else zone.unrelated
    if not dangling:
        shared_files.write_text(target / ".gitignore", "*\n")
    shared_files.symlink(folder, target)
    before = snapshot(shared_files, target)

    assert recover_zone_claude(zone.ports, zone.launch, zone.claude, zone.memory) is False
    assert snapshot(shared_files, folder) == ("link", str(target))
    assert snapshot(shared_files, target) == before
