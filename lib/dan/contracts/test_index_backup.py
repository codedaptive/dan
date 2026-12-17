# codechi:test zit
"""Index snapshots work for both committed images and a live database."""

import pytest


def test_committed_snapshot(database):
    backup, files, source, read = database
    target = source.with_name("staged")
    backup.snapshot(source, target)
    assert read(target) == "original"
    assert files.exists(source)


@pytest.mark.parametrize("corrupt", [False, True])
def test_unusable_source(database, corrupt):
    backup, files, path, _ = database
    source = path.with_name("unusable")
    if corrupt:
        files.write(source, b"not a database")
    with pytest.raises(OSError):
        backup.snapshot(source, path.with_name("staged"))
    assert files.exists(source) == corrupt


def test_index_nodes(database):
    backup, files, source, _ = database
    assert backup.nodes(source, "a.py") == [("method", "run", 4, 18)]
    assert backup.nodes(source, "gone.py") == []
    absent = source.with_name("absent")
    assert backup.nodes(absent, "a.py") is None
    assert not files.exists(absent)
