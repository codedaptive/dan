from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from dan.model.wuji_record import WujiRecord
from dan.paths.wuji_record import wuji_record
from dan.paths.wuji_record_at import wuji_record_at


class Files:
    def __init__(self, entries):
        self.entries = entries

    def read_text(self, path):
        value = self.entries.get(path, FileNotFoundError(path))
        if isinstance(value, Exception):
            raise value
        return value.decode("utf-8") if isinstance(value, bytes) else value


REQUEST = {"kind": "request", "zone": "shared", "base": "0123456789abcdef0123456789abcdef01234567", "request": "r", "work_order_paths": ["a"], "needed_paths": ["b"], "parent": "zone"}
REQUEST_JSON = '{"kind":"request","zone":"shared","base":"0123456789abcdef0123456789abcdef01234567","request":"r","work_order_paths":["a"],"needed_paths":["b"],"parent":"zone"}'


@pytest.mark.parametrize("entries, expected, kind, zone", [
    pytest.param({Path("/work/r/.git"): "gitdir: ../g/worktrees/r", Path("/work/r/../g/worktrees/r/wuji-folder.json"): REQUEST_JSON}, WujiRecord(Path("/work/r/../g/worktrees/r"), REQUEST), "request", "shared", id="relative-request"),
    pytest.param({Path("/work/r/.git"): "gitdir: /git/zone", Path("/git/zone/wuji-folder.json"): '{"kind":"zone","zone":"shared"}'}, WujiRecord(Path("/git/zone"), {"kind": "zone", "zone": "shared"}), "zone", "shared", id="absolute-zone"),
    pytest.param({Path("/work/r/.git"): "gitdir: /git/zone\r\njunk", Path("/git/zone/wuji-folder.json"): '{"kind":"zone","zone":"shared"}'}, WujiRecord(Path("/git/zone"), {"kind": "zone", "zone": "shared"}), "zone", "shared", id="first-line-cr"),
    pytest.param({}, None, None, None, id="missing-dot-git"),
    pytest.param({Path("/work/r/.git"): IsADirectoryError()}, None, None, None, id="directory-dot-git"),
    pytest.param({Path("/work/r/.git"): "not a gitdir"}, None, None, None, id="invalid-first-line"),
    pytest.param({Path("/work/r/.git"): "gitdir: /git/zone"}, None, None, None, id="missing-record"),
    pytest.param({Path("/work/r/.git"): "gitdir: /git/zone", Path("/git/zone/wuji-folder.json"): "{"}, None, None, None, id="bad-json"),
    pytest.param({Path("/work/r/.git"): "gitdir: /git/zone", Path("/git/zone/wuji-folder.json"): b"\xff"}, None, None, None, id="non-utf8"),
    pytest.param({Path("/work/r/.git"): "gitdir: /git/zone", Path("/git/zone/wuji-folder.json"): "[]"}, None, None, None, id="non-dict"),
])
def test_wuji_record(entries, expected, kind, zone):
    result = wuji_record(Files(entries), Path("/work/r"))
    assert result == expected
    if result is not None:
        assert result.kind == kind
        assert result.zone == zone


@pytest.mark.parametrize("entries, expected", [
    pytest.param({Path("/git/zone/wuji-folder.json"): '{"kind":"zone","zone":"shared"}'}, {"kind": "zone", "zone": "shared"}, id="record"),
    pytest.param({}, None, id="missing"),
    pytest.param({Path("/git/zone/wuji-folder.json"): "{"}, None, id="bad-json"),
    pytest.param({Path("/git/zone/wuji-folder.json"): "[]"}, None, id="non-dict"),
])
def test_wuji_record_at(entries, expected):
    assert wuji_record_at(Files(entries), Path("/git/zone")) == expected


def test_wuji_record_model():
    record = WujiRecord(Path("/git/zone"), {"kind": "zone"})
    assert record == WujiRecord(Path("/git/zone"), {"kind": "zone"})
    with pytest.raises(FrozenInstanceError):
        record.git_dir = Path("/other")
