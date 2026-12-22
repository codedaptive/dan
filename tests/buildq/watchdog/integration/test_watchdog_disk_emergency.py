# codechi:test zit
"""Unit tests for the watchdog's disk emergency (D420; Bob, 2026-11-13, creator #4178: below 20 GB free, delete Time
Machine's local snapshots, the compile cache's generations other than the newest, and sccache's entries beyond its
cap, and log each action). Every path is a temp folder and every command a fake: nothing here touches
this machine's snapshots or caches."""


import pytest
from dan.buildq.watchdog.disk_emergency import disk_emergency
from dan.buildq.watchdog.sccache_cap import sccache_cap
from dan.buildq.watchdog.size_bytes import size_bytes
from dan.model.process import Result
from dan.testing.buildq import Snapshots

GIB = 2 ** 30
OLD, NEW = "2026-11-13-120007", "2026-11-13-130012"
LISTING = f"Snapshot dates for volume group containing disk /:\n{NEW}\n{OLD}\n"
SCCACHE = [f"entry{i}" for i in range(5)]       # 100 bytes each, entry0 the oldest
# Each row: the setup (free GB, tmutil's listing and the dates it refuses to delete, the compile cache's folders and
# files, sccache's cap with its five entries) and what follows (the snapshot dates deleted, None when tmutil is not
# asked at all; the number of lines returned; what stays in the cache and goes to the trash; the sccache entries
# left; a token every returned line holds).
ROWS = {
    "at-or-above-20-gb-nothing-is-looked-at": (
        dict(free=20.0, listing=LISTING, folders=["v1.53", "v1.54"]),
        dict(deleted=None, lines=0, left=["v1.53", "v1.54"])),
    "snapshots-deleted-oldest-first": (
        dict(listing=LISTING), dict(deleted=[OLD, NEW], lines=2)),
    "snapshots-that-will-not-go-are-logged": (
        dict(listing=LISTING, refuse={OLD, NEW}), dict(deleted=[OLD, NEW], lines=2, line_has="not deleted")),
    "compile-cache-generations-but-the-newest-go-and-nothing-else": (
        dict(folders=["v1.9", "v1.10", "v1.53", "v1.54", "notes"], files=["lock", "v1.validation"]),
        dict(lines=1, left=["lock", "notes", "v1.54", "v1.validation"], trashed=["v1.10", "v1.53", "v1.9"])),
    "one-generation-alone-is-the-newest-and-stays": (dict(folders=["v1.54"]), dict(left=["v1.54"])),
    "sccache-loses-its-oldest-files-down-to-its-cap": (
        dict(cap=250), dict(lines=1, sccache=["entry3", "entry4"])),
    "sccache-within-its-cap-is-left-alone": (dict(cap=500), dict()),
}


@pytest.mark.parametrize("given,want", ROWS.values(), ids=ROWS)
def test_disk_emergency(ports, tmp_path, given, want, capsys):
    root = tmp_path
    given = {"free": 12.0, "listing": "", "refuse": (), "folders": [], "files": [], "cap": 10 ** 12, **given}
    want = {"deleted": [], "lines": 0, "left": [], "trashed": [], "sccache": SCCACHE, "line_has": "", **want}
    cache, sccache, trash = root / "moot-compilation-cache" / "builtin", root / "sccache", root / "trash"
    ports.files.ensure_folder(cache)
    for folder in given["folders"]:
        ports.files.ensure_folder(cache / folder)
    for file in given["files"]:
        ports.files.write_atomic(cache / file, "x")
    for i, entry in enumerate(SCCACHE):
        ports.files.ensure_folder(sccache / str(i % 2))
        ports.files.write_atomic(sccache / str(i % 2) / entry, b"x" * 100)
        ports.clock.sleep(1)
    snapshots = Snapshots(given["listing"], given["refuse"])
    ports.proc.programs["tmutil"] = snapshots
    ports.proc.programs["sh"] = lambda call: (0, Result(0))
    lines = disk_emergency(ports, free=lambda: given["free"], cache=cache, sccache=sccache,
                           cap=given["cap"], trash=trash)
    calls = [list(p.invocation.argv) for p in ports.proc.processes.values()]
    spawned = [argv for argv in calls if argv[0] == "sh"]
    assert not [argv for argv in calls if any("herdr" in str(a) or "codeteam2" in str(a) for a in argv)]
    out = capsys.readouterr().out
    assert all(line in out for line in lines)
    assert snapshots.calls[1:] == [["tmutil", "deletelocalsnapshots", d] for d in want["deleted"] or []]
    if want["deleted"] is None:
        assert snapshots.calls == []
    assert len(lines) == want["lines"]
    assert all(want["line_has"] in line for line in lines)
    assert sorted(p.name for p in ports.files.glob(cache, "*")) == want["left"]
    trashed = sorted(p.name.split("-", 2)[2] for p in ports.files.glob(trash, "*")) if ports.files.exists(trash) else []
    assert trashed == want["trashed"]
    assert spawned == ([["sh", "-c", f"rm -rf {trash}/*"]] if want["trashed"] else [])
    assert sorted(p.name for p in ports.files.walk_files(sccache)) == want["sccache"]


def test_size_bytes_reads_sizes_as_sccache_does():
    for text, size in (("80G", 80 * GIB), ("512M", 512 * 2 ** 20), ("1T", 2 ** 40), ("1234", 1234),
                      ("lots", None), (None, None)):
        assert size_bytes(text) == size


def test_sccache_cap(ports, tmp_path):
    config = '[cache.disk]\ndir = "/x"\nsize = 214748364800\n'
    rows = {"the-smallest-team-cap-wins-over-the-config-file": (
                {"a": '[env]\nSCCACHE_CACHE_SIZE = "120G"\n', "b": '[env]\nSCCACHE_CACHE_SIZE = "80G"\n',
                 "c": 'product = "c"\n'}, config, 80 * GIB),
            "with-no-team-setting-the-config-file-says": ({"c": 'product = "c"\n'}, config, 200 * GIB),
            "with-neither-there-is-no-cap": ({}, None, None)}
    for name, (teams, conf, cap) in rows.items():
        root = tmp_path / name
        ports.files.ensure_folder(root / "teams")
        for team, text in teams.items():
            ports.files.write_atomic(root / "teams" / f"{team}.toml", text)
        if conf:
            ports.files.write_atomic(root / "config", conf)
        assert sccache_cap(ports, teams=root / "teams", devlop=root, config=root / "config") == cap
