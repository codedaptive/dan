# codechi:test zut
import json

import pytest

from dan.ports.ps_survivor import PsSurvivor


@pytest.mark.parametrize("record,expected,exists", [
    ('{"pid": 100, "started": 1234.5}', 100, True),
    ('{"pid": 999, "started": 1234.5}', None, False),
    ('{', None, False),
    ('{"pid": "100", "started": 1234.5}', None, False),
    ('{"pid": 100, "started": 1234}', None, False),
    ('{"pid": 100, "started": NaN}', None, False),
    ('{"pid": 100, "started": Infinity}', None, False),
    (None, None, False),
], ids=["alive", "dead", "malformed", "pid-type", "started-type", "nan", "infinity", "missing"])
def test_live_pid(survivor_setup, record, expected, exists):
    s = survivor_setup
    if record is not None:
        s.files.ensure_folder(s.path.parent)
        s.files.write_text(s.path, record)
    gate = PsSurvivor(s.proc, s.files, s.clock, s.path)
    assert gate.live_pid() == expected
    assert s.files.exists(s.path) is exists


@pytest.mark.parametrize("check_live", [False, True], ids=["missing-folder", "live-roundtrip"])
def test_save(survivor_setup, check_live):
    s = survivor_setup
    gate = PsSurvivor(s.proc, s.files, s.clock, s.path)
    gate.save(s.pid)
    assert json.loads(s.files.read_text(s.path)) == {"pid": 100, "started": 1234.5}
    if check_live:
        assert gate.live_pid() == 100
