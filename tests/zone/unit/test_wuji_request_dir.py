# codechi:test zut
"""Request folder records fail closed when damaged or unreadable."""
import errno
import os

import pytest
from dan.model.errors import FileError, WujiRecordFault
from dan.testing.zone import fake_tree
from dan.zone.wuji_request_dir import wuji_request_dir


@pytest.mark.parametrize("content,unreadable,gitdir,expected", [
    pytest.param('{"kind": "request", "zone": "zonetool"}', False, None, "request", id="request"),
    pytest.param('{"kind": "zone", "zone": "zonetool"}', False, None, None, id="zone"),
    pytest.param('{"kind": "attempt", "zone": "zonetool"}', False, None, None, id="attempt"),
    pytest.param(None, False, None, None, id="missing"),
    pytest.param('{"kind": "unknown", "zone": "zonetool"}', False, None, SystemExit, id="unknown-kind"),
    pytest.param('{"zone": "zonetool"}', False, None, SystemExit, id="missing-kind"),
    pytest.param('{"kind": "zone", "zone": 1}', False, None, SystemExit, id="zone-not-string"),
    pytest.param('{"kind": "attempt", "zone": "zonetool", "work_order_paths": "a"}',
                 False, None, SystemExit, id="paths-not-list"),
    pytest.param('{"kind": "zone", "zone": "zonetool", "needed_paths": ["a", 1]}',
                 False, None, SystemExit, id="paths-non-string"),
    pytest.param('[]', False, None, SystemExit, id="not-object"),
    pytest.param('{"kind": ', False, None, SystemExit, id="bad-json"),
    pytest.param(b'\xff\xfe{}', False, None, SystemExit, id="not-utf8"),
    pytest.param('{"kind": "request", "zone": "zonetool"}', True, None, SystemExit, id="unreadable"),
    pytest.param('[' * 10**6 + ']' * 10**6, False, None, SystemExit, id="too-deep"),
    pytest.param('{"kind": "request", "zone": "zonetool"}', False, "relative", "request", id="relative-gitdir"),
    pytest.param('{"kind": "request", "zone": "zonetool"}', False, "empty", None, id="empty-gitdir"),
    pytest.param('{"kind": "request", "zone": "zonetool"}', False, "multiline", "request", id="multiline-gitdir"),
    pytest.param('{"kind": "request", "zone": "zonetool"}', False, "unsearchable", SystemExit, id="unsearchable-gitdir"),
    pytest.param('{"kind": "request", "zone": "zonetool"}', False, "unreadable-git", SystemExit, id="unreadable-git"),
])
def test_wuji_request_dir(zone_ports, tmp_path, monkeypatch, capsys, content, unreadable, gitdir, expected):
    folder = tmp_path / "request"
    git_dir = tmp_path / "gitdir"
    record = git_dir / "wuji-folder.json"
    git_line = f"gitdir: {git_dir}\n"
    if gitdir == "relative":
        git_line = "gitdir: ../gitdir\n"
    elif gitdir == "empty":
        git_line = "gitdir: \n"
    elif gitdir == "multiline":
        git_line += "second line\n"
    fake_tree(zone_ports.files, folder, {".git": git_line})
    zone_ports.files.ensure_folder(git_dir)
    if content is not None:
        fake_tree(zone_ports.files, git_dir, {"wuji-folder.json": content})
    if gitdir == "empty":
        fake_tree(zone_ports.files, folder, {"wuji-folder.json": content})
    calls = []
    if gitdir in ("unsearchable", "unreadable-git", "multiline"):
        def record_path(files, path):
            calls.append((files, path))
            if gitdir == "unsearchable":
                raise WujiRecordFault(record, "Permission denied")
            if gitdir == "unreadable-git":
                raise WujiRecordFault(folder / ".git", "Permission denied")
            return record

        monkeypatch.setattr("dan.zone.wuji_request_dir.record_path", record_path)
    if unreadable:
        read_text = zone_ports.files.read_text

        def read_record(path, **kwargs):
            if path == record:
                raise FileError(errno.EACCES, os.strerror(errno.EACCES), str(path))
            return read_text(path, **kwargs)

        monkeypatch.setattr(zone_ports.files, "read_text", read_record)
    if expected is None:
        assert wuji_request_dir(folder, ports=zone_ports) is None
        return
    if expected == "request":
        assert wuji_request_dir(folder, ports=zone_ports) == zone_ports.files.resolve(git_dir)
        if gitdir == "multiline":
            assert len(calls) == 1 and calls[0][0] is zone_ports.files and calls[0][1] == folder
        return
    with pytest.raises(expected) as excinfo:
        wuji_request_dir(folder, ports=zone_ports)
    assert excinfo.value.code == 5
    if gitdir in ("unsearchable", "unreadable-git"):
        assert len(calls) == 1 and calls[0][0] is zone_ports.files and calls[0][1] == folder
    stderr = capsys.readouterr().err.strip()
    assert stderr
    assert "\n" not in stderr
    assert str(folder / ".git" if gitdir == "unreadable-git" else record) in stderr
    assert "needs cutting again" in stderr
