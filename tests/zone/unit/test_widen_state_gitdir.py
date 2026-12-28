# codechi:test zut
"""Widen state accepts only valid worktree gitdir records."""
import errno
import os

import pytest
from dan.model.errors import FileError
from dan.testing.zone import fake_tree
from dan.zone.widen_request import widen_state


@pytest.mark.parametrize("shape,content,land,found", [
    pytest.param("folder", None, True, False, id="git-directory"),
    pytest.param("missing", None, True, False, id="missing-git"),
    pytest.param("unreadable", "gitdir: {gitdir}\n", True, False, id="unreadable-git"),
    pytest.param("file", b"\xff\xfe", True, False, id="non-utf8"),
    pytest.param("file", "", True, False, id="empty-file"),
    pytest.param("file", "ref: x\n", True, False, id="not-gitdir"),
    pytest.param("file", "gitdir: \n", True, False, id="empty-gitdir"),
    pytest.param("file", "gitdir:{gitdir}\n", True, False, id="no-space"),
    pytest.param("file", "gitdir: {gitdir}\n", True, True, id="absolute-gitdir"),
    pytest.param("file", "gitdir: ../../../../gitdirs/request-42\n", True, True, id="relative-gitdir"),
    pytest.param("file", "gitdir: {gitdir}\nsecond line\n", True, True, id="multiline-gitdir"),
    pytest.param("file", "gitdir: {gitdir}\n", False, False, id="missing-land-record"),
])
def test_widen_state_gitdir(zone_ports, tmp_path, monkeypatch, shape, content, land, found):
    folder = tmp_path / "team/wo/z/request-42"
    gitdir = tmp_path / "gitdirs/request-42"
    zone_ports.files.ensure_folder(folder)
    zone_ports.files.ensure_folder(gitdir)
    if land:
        fake_tree(zone_ports.files, tmp_path, {"team/land/wo/request-42.json": "invalid json"})
    if shape == "folder":
        zone_ports.files.ensure_folder(folder / ".git")
    elif content is not None:
        if isinstance(content, str):
            content = content.replace("{gitdir}", str(gitdir))
        fake_tree(zone_ports.files, folder, {".git": content})
    if shape == "unreadable":
        read_text = zone_ports.files.read_text

        def denied(path, **kwargs):
            if path == folder / ".git":
                raise FileError(errno.EACCES, os.strerror(errno.EACCES), str(path))
            return read_text(path, **kwargs)

        monkeypatch.setattr(zone_ports.files, "read_text", denied)
    expected = (zone_ports.files.resolve(gitdir) / "codeteam-widen.json", None) if found else None
    assert widen_state(folder, ports=zone_ports) == expected
