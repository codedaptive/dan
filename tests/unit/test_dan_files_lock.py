import os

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
