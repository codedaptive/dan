"""Run against a fresh temporary folder and the same namespace in memory."""
import errno
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

from dan.model.errors import (
    ClockError,
    FileError,
    ManifestDepthError,
    ManifestError,
    TextError,
)
from dan.ports.files import Files

pytest_plugins = ["dan.contracts.program.files"]


def test_text_and_bytes(files: Files, record_folder):
    path = record_folder / "log"
    files.write_atomic(path, "café\r\nsecond\r")
    files.append(str(path), b"\xff")
    assert files.read_bytes(path) == b"caf\xc3\xa9\r\nsecond\r\xff"
    with pytest.raises(TextError):
        files.read_text(path)
    assert files.read_text(path, errors="replace") == "café\nsecond\n\ufffd"
    assert files.read_text(path, errors="ignore") == "café\nsecond\n"


def test_manifest(files: Files, record_folder):
    path = record_folder / "team.toml"
    files.write_atomic(path, "")
    assert files.read_manifest(path) == {}
    files.write_atomic(path, 'product="café"\r\n[extra]\r\nx=0')
    expected = {"product": "café", "extra": {"x": 0}}
    assert files.read_manifest(path) == expected
    assert files.read_manifest(path, binary=True) == expected
    files.write_atomic(path, "one=1\rtwo=2")
    assert files.read_manifest(path) == {"one": 1, "two": 2}
    with pytest.raises(ManifestError):
        files.read_manifest(path, binary=True)


@pytest.mark.parametrize("binary", [False, True])
def test_manifest_errors(files: Files, record_folder, binary):
    path = record_folder / "team.toml"
    for data, kind in [(b"\xff", TextError), ("bad=[", ManifestError),
                       ("x=" + "[" * 5000 + "]" * 5000, ManifestDepthError)]:
        files.write_atomic(path, data)
        with pytest.raises(kind) as caught:
            files.read_manifest(path, binary=binary)
        assert str(caught.value) == str(caught.value.__cause__)


def test_atomic_publication(files: Files, record_folder):
    path = record_folder / "job"
    files.write_atomic(path, "first", mode=0o600)
    old = files.info(path)
    assert old.mode == 0o600 and old.size == 5 and old.is_file and not old.is_dir
    files.write_atomic(path, b"next", durable=True, preserve_mode=True)
    new = files.info(path)
    assert new.inode != old.inode and new.mode == old.mode
    assert files.read_bytes(path) == b"next"
    assert files.list_folder(record_folder) == ["job"]


def test_failed_write(files: Files, record_folder):
    path = record_folder / "job"
    files.write_atomic(path, "saved", preserve_mode=True)
    assert files.info(path).mode == 0o644
    with pytest.raises(TextError):
        files.write_atomic(path, "\ud800")
    # Replacing a directory fails after creating the sibling temporary file.
    before = files.list_folder(record_folder.parent)
    with pytest.raises(FileError):
        files.write_atomic(record_folder, "invalid")
    assert files.list_folder(record_folder.parent) == before
    assert files.read_text(path) == "saved"
    assert files.list_folder(record_folder) == ["job"]


def test_append_and_info(files: Files, record_folder):
    path = record_folder / ".log"
    files.append(path, "café", mode=0o600)
    before = files.info(path)
    files.append(path, "\n")
    after = files.info(path)
    assert after.inode == before.inode and after.mode == 0o600
    assert after.size == 6 and files.read_text(path) == "café\n"
    assert after.mtime_ns >= before.mtime_ns and after.mtime == after.mtime_ns / 1e9


def test_claim_and_remove(files: Files, record_folder):
    notice, shown = record_folder / "notice", record_folder / ".shown"
    files.append(shown, "old")
    files.write_atomic(notice, "new")
    assert files.info(record_folder).is_dir
    assert files.list_folder(record_folder) == [".shown", "notice"]
    before = files.info(notice)
    files.move_atomic(notice, shown)
    assert not files.exists(notice) and files.exists(shown)
    assert files.info(shown) == before
    with pytest.raises(FileError):
        files.move_atomic(notice, shown)
    assert files.read_text(shown) == "new"
    files.remove(shown)
    files.remove(shown, missing_ok=True)
    assert files.list_folder(record_folder) == []


@pytest.mark.parametrize("operation", ["read_text", "read_bytes", "read_manifest", "info", "list_folder", "remove"])
def test_missing(files: Files, record_folder, operation):
    path = record_folder / "missing"
    with pytest.raises(FileError) as caught:
        getattr(files, operation)(path)
    assert caught.value.errno == errno.ENOENT and caught.value.filename == str(path)


def test_bad_parent(files: Files, record_folder):
    path = record_folder / "missing" / "record"
    for operation in [files.write_atomic, files.append]:
        with pytest.raises(FileError) as caught:
            operation(path, "text")
        assert caught.value.errno == errno.ENOENT
    with pytest.raises(FileError):
        files.lock(path)
    files.append(path.parent, "file")
    with pytest.raises(FileError) as caught:
        files.list_folder(path.parent)
    assert caught.value.errno == errno.ENOTDIR


def test_lock_probe(files: Files, record_folder):
    path = record_folder / "warm"
    with pytest.raises(FileError) as caught:
        files.lock(path, create=False, timeout=0)
    assert caught.value.errno == errno.ENOENT and not files.exists(path)
    files.append(path, "kept")
    token = files.lock(path, timeout=0)
    assert token is not None
    try:
        assert files.lock(str(path), timeout=0, create=False) is None
        assert files.lock(path, timeout=-1) is None
        assert files.read_text(path) == "kept"
    finally:
        files.unlock(token)
    probe = files.lock(path, create=False, timeout=0)
    assert probe is not None
    files.unlock(probe)


def test_lock_timeout(files: Files, record_folder, wait_clock):
    elapsed, _ = wait_clock
    path = record_folder / "lock"
    token = files.lock(path)
    assert token is not None
    try:
        for _ in range(2):
            start = elapsed()
            assert files.lock(path, timeout=0.01) is None
            assert elapsed() - start >= 0.009
    finally:
        files.unlock(token)
    next_token = files.lock(path, timeout=1)
    assert next_token is not None
    files.unlock(next_token)
    with pytest.raises(ClockError):
        files.lock(path, timeout=float("nan"))


def test_blocking_handoff(files: Files, record_folder):
    path = record_folder / "lock"
    first = files.lock(path)
    started = Event()

    def take():
        started.set()
        return files.lock(path)

    with ThreadPoolExecutor(max_workers=1) as pool:
        waiting = pool.submit(take)
        try:
            assert started.wait(2)
            assert not waiting.done()
        finally:
            files.unlock(first)
        second = waiting.result(timeout=2)
        assert second is not None
        files.unlock(second)


def test_locked_record(files: Files, record_folder):
    path = record_folder / ".lock"
    token = files.lock(path)
    assert files.info(path).mode == 0o600
    try:
        files.write_locked(token, "holder")
        files.write_locked(token, b"id")
        assert files.read_text(path) == "id"
        assert files.lock(path, timeout=0) is None
        files.write_atomic(path, "replacement")
        files.write_locked(token, b"")
        assert files.read_text(path) == "replacement"
        other = files.lock(path, timeout=0)
        assert other is not None
        files.unlock(other)
    finally:
        files.unlock(token)
    for operation in (lambda: files.unlock(token), lambda: files.write_locked(token, "")):
        with pytest.raises(FileError) as caught:
            operation()
        assert caught.value.errno == errno.EBADF


def test_byte_window(files: Files, record_folder):
    path = record_folder / "transcript"
    files.write_atomic(path, b"one\ntwo\n")
    assert files.read_bytes(path, offset=4) == b"two\n"
    assert files.read_bytes(path, offset=3, limit=2) == b"\nt"
    assert files.read_bytes(path, offset=7, limit=8) == b"\n"
    assert files.read_bytes(path, limit=0) == files.read_bytes(path, offset=9) == b""
    with pytest.raises(FileError) as caught:
        files.read_bytes(path, offset=-1)
    assert caught.value.errno == errno.EINVAL


@pytest.mark.parametrize("bound", [None, 2])
def test_timed_handoff(files: Files, record_folder, wait_clock, bound):
    elapsed, call_later = wait_clock
    path = record_folder / "lock"
    holder = files.lock(path)
    start = elapsed()
    call_later(0.025, lambda: files.unlock(holder))
    second = files.lock(path, timeout=bound)
    assert second is not None
    try:
        assert elapsed() - start >= 0.024
        assert files.lock(path, timeout=0) is None
    finally:
        files.unlock(second)


def test_private_copy(files, record_folder):
    source = record_folder / "index"
    files.write_atomic(source, b"index", mode=0o600)
    folder = files.temporary_folder()
    try:
        assert files.info(folder).mode == 0o700
        nested = folder + "/a/b"
        files.ensure_folder(nested)
        files.ensure_folder(nested, private=True)
        assert files.info(nested).mode == 0o700
        index = nested + "/index"
        files.copy_metadata_and_bytes(source, index)
        assert files.read_bytes(index) == b"index"
        assert files.info(index).mtime_ns == files.info(source).mtime_ns
        assert files.info(index).mode == 0o600
        with pytest.raises(FileError):
            files.discard_folder(record_folder)
    finally:
        files.discard_folder(folder)
    assert not files.exists(folder) and files.exists(source)
