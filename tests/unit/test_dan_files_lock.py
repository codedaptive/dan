import errno
import os
import sys

import pytest


@pytest.mark.parametrize("case", ["exclusive", "waits_forever", "expiry"])
def test_windows_lock(windows_files, tmp_path, case):
    files, fake = windows_files
    path = tmp_path / "lock"
    first = files.lock(path, timeout=0)
    assert first is not None
    assert fake.calls and fake.calls[0][1] == fake.LK_NBLCK
    if case == "exclusive":
        assert files.lock(path, timeout=0) is None
        files.unlock(first)
        second = files.lock(path, timeout=0)
        assert second is not None
        files.unlock(second)
    elif case == "waits_forever":
        fake.release = lambda: files.unlock(first)
        second = files.lock(path)
        assert second is not None
        assert fake.failures == 2
        files.unlock(second)
    else:
        assert files.lock(path, timeout=0.05) is None
        files.unlock(first)


def test_windows_unlock(windows_files, tmp_path):
    files, fake = windows_files
    token = files.lock(tmp_path / "lock", timeout=0)
    assert token is not None
    fd, mode, position = fake.calls[-1]
    assert mode == fake.LK_NBLCK
    files.unlock(token)
    assert fake.calls[-1] == (fd, fake.LK_UNLCK, position)
    assert not fake.held


@pytest.mark.parametrize("contended", [False, True], ids=["available", "held"])
def test_windows_append(windows_files, tmp_path, contended):
    files, fake = windows_files
    path = tmp_path / "log"
    holder = files.lock(path, timeout=0) if contended else None
    if contended:
        assert holder is not None

        def release():
            assert path.read_bytes() == b""
            files.unlock(holder)

        fake.release = release
    holder_fd = fake.calls[-1][0] if contended else None
    before = len(fake.calls)
    files.append(path, "x", locked=True)
    records = zip(fake.calls[before:], fake.sizes[before:], strict=True)
    calls, sizes = zip(*[(call, size) for call, size in records if call[0] != holder_fd], strict=True)
    assert path.read_bytes() == b"x"
    assert calls[0][1] in (fake.LK_LOCK, fake.LK_NBLCK)
    assert sizes == (0,) * (len(sizes) - 1) + (1,)
    assert fake.failures == (2 if contended else 0)
    assert calls[-1] == (calls[0][0], fake.LK_UNLCK, calls[0][2])
    assert not fake.held


@pytest.mark.parametrize("case", ["dangling", pytest.param("swapped", marks=pytest.mark.skipif(
    sys.platform == "win32", reason="Windows creates through CreateFileW, never os.open with O_EXCL"))],
    ids=["dangling", "swapped"])
def test_lock_refuses_symlink_on_create(monkeypatch, tmp_path, case):
    from dan.adapters import files as files_module
    from dan.adapters.files import LocalFiles
    from dan.model.errors import FileError

    path = tmp_path / "lock"
    target = tmp_path / "victim"
    if case == "dangling":
        path.symlink_to(target)
    else:
        target.write_text("untouched")
    real_open = os.open
    opened = []

    def windows_open(name, flags, mode=0o777, *, dir_fd=None):
        if os.fspath(name) == os.fspath(path) and flags & os.O_EXCL:
            if case == "swapped":
                path.symlink_to(target)
            fd = real_open(name, flags & ~os.O_EXCL, mode, dir_fd=dir_fd)
            opened.append(fd)
            return fd
        return real_open(name, flags, mode, dir_fd=dir_fd)

    monkeypatch.setattr(files_module.os, "open", windows_open)
    files = LocalFiles()
    token = None
    try:
        with pytest.raises(FileError) as error:
            token = files.lock(path, follow=False)
        assert error.value.errno == errno.ELOOP
        if case == "dangling":
            assert not target.exists()
        else:
            assert opened
            with pytest.raises(OSError) as closed:
                os.fstat(opened[0])
            assert closed.value.errno == errno.EBADF
            assert target.read_text() == "untouched"
    finally:
        if token is not None:
            files.unlock(token)


@pytest.mark.parametrize("case", ["flags", "swapped", "junction", "existing", "probe", "existing_swapped"])
def test_windows_create_never_follows(windows_files, monkeypatch, tmp_path, reparse_stat, case):
    from dan.model.errors import FileError

    _, fake_msvcrt = windows_files
    files_module = sys.modules["dan.adapters.files"]
    path = tmp_path / "lock"
    victim = tmp_path / "victim"
    stand_in = tmp_path / "stand-in"
    create_calls = []
    handle_calls = []
    link_fds = []
    victim_opens = []
    real_open, real_fstat = os.open, os.fstat

    def fake_create(name, access, share, disposition, flags):
        create_calls.append((name, access, share, disposition, flags))
        if case == "swapped" and disposition == 1:
            path.symlink_to(victim)
            raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), name)
        if case == "existing_swapped" and disposition == 3:
            path.unlink()
            path.symlink_to(victim)
            link_fds.append(real_open(stand_in, os.O_RDONLY))
            return link_fds[-1]
        if disposition == 3:
            return real_open(name, os.O_RDONLY if case == "probe" else os.O_RDWR)
        return real_open(name, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)

    def fake_open_osfhandle(handle, flags):
        handle_calls.append((handle, flags))
        return handle

    monkeypatch.setattr(files_module, "kernel32_create_file", fake_create, raising=False)
    monkeypatch.setattr(fake_msvcrt, "open_osfhandle", fake_open_osfhandle, raising=False)
    files = files_module.LocalFiles()

    if case in ("junction", "existing", "probe", "existing_swapped"):
        path.write_text("existing")
    if case == "junction":
        real_lstat = os.lstat

        def reparse_lstat(name, *args, **kwargs):
            result = real_lstat(name, *args, **kwargs)
            return reparse_stat(result) if os.fspath(name) == os.fspath(path) else result

        monkeypatch.setattr(files_module.os, "lstat", reparse_lstat)
    if case == "existing_swapped":
        victim.write_text("sentinel")
        stand_in.write_text("link")

        def watched_open(name, flags, mode=0o777, *, dir_fd=None):
            if os.path.realpath(name) == os.path.realpath(victim):
                victim_opens.append(name)
            return real_open(name, flags, mode, dir_fd=dir_fd)

        def reparse_fstat(fd):
            result = real_fstat(fd)
            return reparse_stat(result) if fd in link_fds else result

        monkeypatch.setattr(files_module.os, "open", watched_open)
        monkeypatch.setattr(files_module.os, "fstat", reparse_fstat)

    token = None
    try:
        if case in ("flags", "existing", "probe"):
            token = files.lock(path, create=case != "probe", follow=False)
            assert token is not None
            assert len(create_calls) == 1
            name, access, share, disposition, flags = create_calls[0]
            assert os.fspath(name) == os.fspath(path)
            assert access == (0x80000000 if case == "probe" else 0xC0000000)
            assert share == 3
            assert disposition == (1 if case == "flags" else 3)
            assert flags & 0x00200000
            assert len(handle_calls) == 1
        elif case == "existing_swapped":
            error = None
            try:
                token = files.lock(path, follow=False)
            except FileError as caught:
                error = caught
            assert len(create_calls) == 1
            assert create_calls[0][3] == 3
            assert error is not None and error.errno == errno.ELOOP
            assert victim.read_text() == "sentinel"
            assert not victim_opens
            assert len(link_fds) == 1
            with pytest.raises(OSError) as closed:
                real_fstat(link_fds[0])
            assert closed.value.errno == errno.EBADF
        else:
            with pytest.raises(FileError) as error:
                token = files.lock(path, follow=False)
            assert error.value.errno == errno.ELOOP
            if case == "swapped":
                assert len(create_calls) == 1
                assert not victim.exists()
            else:
                assert not create_calls
    finally:
        if token is not None:
            files.unlock(token)


def test_write_locked_without_pwrite(monkeypatch, tmp_path):
    from dan.adapters.files import LocalFiles

    files = LocalFiles()
    path = tmp_path / "holder"
    token = files.lock(path, timeout=0)
    assert token is not None
    try:
        monkeypatch.delattr(os, "pwrite", raising=False)
        files.write_locked(token, "holder")
        files.write_locked(token, b"id")
        assert path.read_bytes() == b"id"
    finally:
        files.unlock(token)
