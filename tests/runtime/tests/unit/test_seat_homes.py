# codechi:test zut
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.seat_homes import make_seat_homes


@pytest.mark.parametrize("row, dry_run, existing, folders, expected", [
    ({"home": "~/seat"}, False, False, (True, True, True), ["seat: made /root/seat"]),
    ({"home": "~/seat"}, True, False, (False, False, False), ["seat: would make /root/seat"]),
    ({"home": "~/seat"}, False, True, (True, False, False), []),
    ({}, False, False, (False, False, False), []),
    ({"home": "~/seat", "external": True}, False, False, (False, False, False), []),
], ids=["missing-home", "dry-run", "existing-home", "no-home-key", "external"])
def test_make_seat_homes(row, dry_run, existing, folders, expected):
    files = FakeFiles(Path("/root"), clock=FakeClock())
    home = Path("/root/seat")
    if existing:
        files.ensure_folder(home)
        files.write_text(home / "kept.txt", "original")
    assert make_seat_homes(files, {"seat": row}, lambda name: Path("/root") / name, dry_run) == expected
    for path, present in zip((home, home / "ledger", home / "scratchpad"), folders):
        assert files.exists(path) is present
        if present:
            assert files.is_dir(path)
    if existing:
        assert files.read_text(home / "kept.txt") == "original"
