# codechi:test zut
"""Request folder records fail closed when damaged or unreadable."""
import errno
import os

import pytest
from dan.model.errors import FileError
from dan.testing.zone import fake_tree
from dan.zone.wuji_request_dir import wuji_request_dir


@pytest.mark.parametrize("content,unreadable,expected", [
    pytest.param('{"kind": "request", "zone": "zonetool"}', False, "request", id="request"),
    pytest.param('{"kind": "zone", "zone": "zonetool"}', False, None, id="zone"),
    pytest.param('{"kind": "attempt", "zone": "zonetool"}', False, None, id="attempt"),
    pytest.param(None, False, None, id="missing"),
    pytest.param('{"kind": "unknown", "zone": "zonetool"}', False, SystemExit, id="unknown-kind"),
    pytest.param('{"zone": "zonetool"}', False, SystemExit, id="missing-kind"),
    pytest.param('{"kind": "zone", "zone": 1}', False, SystemExit, id="zone-not-string"),
    pytest.param('{"kind": "attempt", "zone": "zonetool", "work_order_paths": "a"}',
                 False, SystemExit, id="paths-not-list"),
    pytest.param('{"kind": "zone", "zone": "zonetool", "needed_paths": ["a", 1]}',
                 False, SystemExit, id="paths-non-string"),
    pytest.param('[]', False, SystemExit, id="not-object"),
    pytest.param('{"kind": ', False, SystemExit, id="bad-json"),
    pytest.param(b'\xff\xfe{}', False, SystemExit, id="not-utf8"),
    pytest.param('{"kind": "request", "zone": "zonetool"}', True, SystemExit, id="unreadable"),
    pytest.param('[' * 10**6 + ']' * 10**6, False, SystemExit, id="too-deep"),
    pytest.param('{"kind": "request", "zone": "zonetool"}', "relative", "request", id="relative-gitdir"),
    pytest.param('{"kind": "request", "zone": "zonetool"}', "empty", None, id="empty-gitdir"),
    pytest.param('{"kind": "request", "zone": "zonetool"}', "multiline", None, id="multiline-gitdir"),
    pytest.param('{"kind": "request", "zone": "zonetool"}', "unsearchable", SystemExit, id="unsearchable-gitdir"),
    pytest.param('{"kind": "request", "zone": "zonetool"}', "unreadable-git", None, id="unreadable-git"),
])
def test_wuji_request_dir(zone_ports, tmp_path, monkeypatch, capsys, content, unreadable, expected):
    folder = tmp_path / "request"
    git_dir = tmp_path / "gitdir"
    record = git_dir / "wuji-folder.json"
    git_line = f"gitdir: {git_dir}\n"
    if unreadable == "relative":
        git_line = "gitdir: ../gitdir\n"
    elif unreadable == "empty":
        git_line = "gitdir: \n"
    elif unreadable == "multiline":
        git_line += "second line\n"
    fake_tree(zone_ports.files, folder, {".git": git_line})
    zone_ports.files.ensure_folder(git_dir)
    if content is not None:
        fake_tree(zone_ports.files, git_dir, {"wuji-folder.json": content})
    if unreadable == "empty":
        fake_tree(zone_ports.files, folder, {"wuji-folder.json": content})
    if unreadable in ("unsearchable", "unreadable-git"):
        target = record if unreadable == "unsearchable" else folder / ".git"
        for name in ("read_text", "read_bytes", "info"):
            original = getattr(zone_ports.files, name)

            def denied(path, *, _original=original, **kwargs):
                if path == target:
                    raise FileError(errno.EACCES, os.strerror(errno.EACCES), str(path))
                return _original(path, **kwargs)

            monkeypatch.setattr(zone_ports.files, name, denied)
        if unreadable == "unsearchable":
            exists = zone_ports.files.exists
            monkeypatch.setattr(zone_ports.files, "exists", lambda path: False if path == record else exists(path))
    if unreadable is True:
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
        return
    with pytest.raises(expected) as excinfo:
        wuji_request_dir(folder, ports=zone_ports)
    assert excinfo.value.code == 5
    stderr = capsys.readouterr().err.strip()
    assert stderr
    assert "\n" not in stderr
    assert str(record) in stderr
    assert "needs cutting again" in stderr
