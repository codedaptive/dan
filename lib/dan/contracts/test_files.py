# codechi:test zit
"""Run against a fresh temporary folder and the same namespace in memory."""
import errno
import stat
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from threading import Event

import pytest

from dan.model.errors import (
    ClockError,
    FileError,
    ManifestDepthError,
    ManifestError,
    TextError,
)
from dan.model.files import FileInfo
from dan.ports.files import Files, is_file


def test_set_times_ns(files: Files, record_folder):
    target, link = record_folder / "source", record_folder / "alias"
    files.write_text(target, "unchanged")
    files.symlink(link, target)
    times = (1_700_000_000_234_567_890, 1_700_000_001_123_456_789)
    files.set_times_ns(target, *times)
    files.set_times_ns(link, *reversed(times))
    info = files.info(target)
    assert (info.atime_ns, info.mtime_ns) == times
    assert files.info(link, follow=False).mtime_ns == times[0]
    assert files.read_text(target) == "unchanged"


def test_create_link(files: Files, record_folder):
    link = record_folder / "pin"
    files.symlink(link, "../missing")
    assert files.is_link(link) and files.link_target(link) == "../missing"
    with pytest.raises(FileError) as caught:
        files.symlink(link, "other")
    assert caught.value.errno == errno.EEXIST
    assert files.link_target(link) == "../missing"


def test_text_and_bytes(files: Files, record_folder):
    path = record_folder / "log"
    files.write_atomic(path, "café\r\nsecond\r")
    files.append(str(path), b"\xff")
    assert files.info(path).birth is not None
    assert files.read_bytes(path) == b"caf\xc3\xa9\r\nsecond\r\xff"
    assert list(files.binary_lines(path)) == [b"caf\xc3\xa9\r\n", b"second\r\xff"]
    assert files.is_dir(record_folder) and not files.is_dir(path) and not files.is_dir(record_folder / "missing")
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


def test_file_info_wall_seconds():
    # At this timestamp a float divisor gives the preceding float, unlike stat().st_mtime.
    info = FileInfo(6, 1797226623036424557, 1, 0o600, False, True)
    assert info.mtime == 1797226623.0364246 == float(Decimal(info.mtime_ns).scaleb(-9))


def test_append_and_info(files: Files, record_folder):
    path = record_folder / ".log"
    files.append(path, "café", mode=0o600)
    before = files.info(path)
    files.append(path, "\n")
    after = files.info(path)
    assert after.inode == before.inode and after.mode == 0o600
    assert after.size == 6 and files.read_text(path) == "café\n"
    # A float divisor rounds epoch nanoseconds before division. Round only the final seconds.
    assert after.mtime_ns >= before.mtime_ns
    assert after.mtime == float(Decimal(after.mtime_ns).scaleb(-9))


def test_claim_and_remove(files: Files, record_folder):
    notice, shown = record_folder / "notice", record_folder / ".shown"
    files.append(shown, "old")
    files.write_atomic(notice, "new")
    assert files.info(record_folder).is_dir
    assert files.list_folder(record_folder) == [".shown", "notice"]
    assert sorted(files.entries(record_folder)) == [shown, notice]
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


def assert_os_cause(error, code, path=None):
    cause = error.__cause__
    assert isinstance(cause, OSError)
    assert not isinstance(cause, FileError)
    assert cause.errno == code
    assert type(cause) is type(OSError(code, "x"))
    if path is not None:
        assert cause.filename == str(path)


@pytest.mark.parametrize("operation, code, path", [
    pytest.param(lambda files, path: files.write_text(path, "text"), errno.ENOENT,
                 lambda folder, link: folder / "missing" / "record", id="write_text nested"),
    pytest.param(lambda files, path: files.read_bytes(path), errno.ENOENT,
                 lambda folder, link: folder / "missing", id="read_bytes plain"),
    pytest.param(lambda files, path: files.write_text(path, "text"), errno.EISDIR,
                 lambda folder, link: str(link), id="write_text folder link"),
])
def test_os_cause(files: Files, record_folder, folder_link, operation, code, path):
    caller_path = path(record_folder, folder_link)
    with pytest.raises(FileError) as caught:
        operation(files, caller_path)
    assert caught.value.errno == code
    assert_os_cause(caught.value, code, caller_path)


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


@pytest.mark.parametrize("timeout", [0, 0.05])
def test_truncating_lock(files: Files, record_folder, timeout):
    path = record_folder / "run.lock"
    token = files.lock(path)
    assert token is not None
    try:
        files.write_locked(token, b"old")
        assert files.lock(path, truncate=True, timeout=timeout) is None
        assert files.read_bytes(path) == b"old"
    finally:
        files.unlock(token)
    token = files.lock(path, truncate=True)
    assert token is not None
    try:
        assert files.read_bytes(path) == b""
    finally:
        files.unlock(token)
    with pytest.raises(ValueError):
        files.lock(path, truncate=True, follow=False)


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
        assert_os_cause(caught.value, errno.EBADF)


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
    assert caught.value.__cause__ is None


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


def test_directory_link(files, record_folder, folder_link):
    assert files.info(folder_link).is_dir
    assert files.is_link(folder_link)
    assert files.resolve(folder_link / "missing") == record_folder / "missing"
    assert files.resolve(folder_link / "..") == record_folder.parent
    assert not files.is_link(record_folder)
    assert not files.is_link(record_folder / "missing")


def test_named_temporary_folder(files, record_folder):
    folder = Path(files.temporary_folder(parent=record_folder, prefix="zt-"))
    try:
        assert folder.parent == record_folder
        assert folder.name.startswith("zt-")
        assert files.info(folder).mode == 0o700
    finally:
        files.discard_folder(folder)
    assert not files.exists(folder)
    with pytest.raises(FileError):
        files.temporary_folder(parent=record_folder / "absent")


def test_glob_forms(files: Files, record_folder):
    visible = record_folder / "visible"
    hidden = record_folder / ".hidden"
    for path in (visible, hidden):
        files.write(path, "queued")
    assert set(files.glob(record_folder, "*")) == {visible, hidden}
    assert files.glob("*", root_dir=record_folder) == [visible.name]
    assert files.glob(str(record_folder / "*")) == [str(visible)]


def test_glob_keeps_dot_prefix(files: Files, record_folder):
    files.ensure_folder(record_folder / "sub")
    files.write(record_folder / "sub/entry", "queued")
    assert files.glob("./sub/e*", root_dir=record_folder) == ["./sub/entry"]
    assert files.glob("./sub/./entry", root_dir=record_folder) == ["./sub/./entry"]
    assert files.glob(f"{record_folder}/./sub/e*") == [f"{record_folder}/./sub/entry"]


def test_output_tree(files, record_folder):
    tree = record_folder / "target"
    trash = record_folder / "trash"
    files.ensure_folder(tree / "debug")
    tool = tree / "debug/tool"
    files.write_atomic(tool, "tool")
    assert not files.executable(tool)
    files.chmod(tool, 0o700)
    assert files.executable(tool) and files.info(tool).mode == 0o700
    assert files.info(tool).atime >= 0
    assert not files.is_link(tool)
    assert files.resolve(tree / "debug/../debug/tool") == tool
    assert files.glob(record_folder, "*/debug/*") == [tool]
    files.move_atomic(tree, trash)
    assert not files.exists(tree)
    assert files.walk_files(trash) == [trash / "debug/tool"]
    files.remove_tree(trash)
    assert not files.exists(trash)


@pytest.mark.parametrize("exists", [False, True])
def test_guard_lock(files, record_folder, make_link, exists):
    path, link = record_folder / "guard", record_folder / "link"
    if exists:
        files.write(path, "unchanged")
    make_link(link, path.name)
    with pytest.raises(FileError) as error:
        files.lock(link, follow=False)
    assert error.value.errno == errno.ELOOP
    assert_os_cause(error.value, errno.ELOOP)
    assert files.exists(path) == exists
    token = files.lock(path, follow=False)
    try:
        assert files.lock(link, timeout=0) is None
        assert files.read_text(path) == ("unchanged" if exists else "")
    finally:
        files.unlock(token)


def test_symlink_metadata(files, record_folder, make_link):
    target, link = record_folder / "program", record_folder / "wrapper"
    files.write_atomic(target, "tool", mode=0o700)
    make_link(link, target)
    assert files.is_link(link) and files.resolve(link) == target
    folder = record_folder / "dir"
    files.ensure_folder(folder)
    make_link(record_folder / "alias", folder)
    assert set(files.walk_files(record_folder)) == {link, target}
    assert files.executable(link) and files.read_bytes(link) == b"tool"
    assert files.info(link).inode == files.info(target).inode
    entry = files.info(link, follow=False)
    assert not entry.is_file and not entry.is_dir and entry.inode != files.info(target).inode
    token = files.lock(link, timeout=0)
    assert token is not None
    try:
        assert files.lock(target, timeout=0) is None
    finally:
        files.unlock(token)
    token = files.lock(target, timeout=0)
    assert token is not None
    files.unlock(token)
    files.remove(link)
    assert not files.exists(link) and files.exists(target)


def test_script_write(files: Files, record_folder):
    path = record_folder / "launch.sh"
    files.write_text(path, "old script\n", mode=0o600)
    inode = files.info(path).inode
    files.write_text(path, "exec é\n", mode=0o755)
    assert files.info(path).inode == inode
    assert files.info(path).mode == 0o755
    assert files.read_bytes(path) == "exec é\n".encode()
    files.write_text(path, "short")
    assert files.read_text(path) == "short"
    assert files.info(path).mode == 0o755


def test_expanduser(files, record_folder):
    assert files.expanduser("~") == str(record_folder)
    assert files.expanduser("~/a//b/") == f"{record_folder}/a//b/"
    assert files.expanduser("~/a//b/", strict=True) == str(record_folder / "a/b")
    assert files.expanduser("here/~/x") == "here/~/x"


def test_realpath_relative(files: Files):
    result = Path(files.realpath("a/b"))
    assert result.is_absolute()
    assert result.parts[-2:] == ("a", "b")
    assert files.is_dir(files.realpath("."))
    assert files.realpath("a/b") == str(Path(files.realpath(".")) / "a" / "b")


def test_resolve_and_stream_records(files: Files, record_folder):
    path = record_folder / "log"
    assert files.resolve(record_folder / "other/../log") == path
    files.write_atomic(path, b"a\rb\r\nc\xe2\x80\xa8d\n\xffend")
    assert list(files.lines(path, errors="replace")) == ["a\n", "b\n", "c\u2028d\n", "\ufffdend"]
    assert list(files.lines(path, errors="ignore"))[-1] == "end"
    with pytest.raises(TextError):
        list(files.lines(path))
    with pytest.raises(FileError):
        list(files.lines(record_folder / "absent"))


def test_write_through_link(files, record_link):
    link, target = record_link
    inode = files.info(target).inode
    files.write_text(link, "changed")
    assert files.is_link(link)
    assert files.info(target).inode == inode
    assert files.read_text(target) == "changed"
    assert files.exists(link) and files.info(link).inode == inode
    assert files.read_text(link) == "changed" and files.read_bytes(link) == b"changed"


def test_script_through_link(files: Files, record_folder, make_link):
    script = record_folder / "launch.sh"
    link = record_folder / "current"
    files.write(script, b"old")
    inode = files.info(script).inode
    make_link(link, script.name)
    files.write_text(link, "exec é\n", mode=0o755)
    assert files.link_target(link) == script.name
    assert files.info(script).inode == inode
    assert files.info(script).mode == 0o755
    assert files.read_text(script) == "exec é\n"


def test_hook_records(files, record_folder, make_link):
    import stat
    directory = record_folder / "dir"
    files.ensure_folder(directory)
    path = directory / "entry"
    files.write(path, "previous")
    before = files.info(path)
    link = record_folder / "link"
    make_link(link, "dir")
    top = next(iter(files.walk(record_folder)))
    assert "link" in top[1] and "link" not in top[2]
    assert files.exists(link / "entry")
    assert files.info(link).is_dir and stat.S_ISLNK(files.link_mode(link))
    assert files.link_target(link) == "dir"
    assert files.same_file(link / "entry", path)
    assert files.realpath(link / "entry") == files.realpath(path)
    files.write(link / "entry", "new")
    files.append(path, " line", locked=True)
    assert files.read_text(link / "entry") == "new line"
    assert files.info(path).inode == before.inode
    files.copy_metadata_and_bytes(link, record_folder / "copy", follow_symlinks=False)
    assert files.link_target(record_folder / "copy") == "dir"
    assert files.info(record_folder / "copy", follow=False).inode != files.info(link, follow=False).inode
    assert files.resolve(record_folder / "copy/entry") == path
    assert files.expand_home("~/dir", str(record_folder)) == str(directory)
    assert files.expand_home("~", "/") == "/"
    assert files.expand_home("~/dir", "/") == "/dir"
    assert files.expand_home("dir/~", "/other") == "dir/~"
    assert files.glob("d*/e*", root_dir=record_folder) == ["dir/entry"]
    assert list(files.walk(directory)) == [(str(directory), [], ["entry"])]
    token = files.lock(path)
    try:
        assert files.lock_descriptor(token) >= 0
        assert files.lock_descriptor(token) == files.lock_descriptor(token)
    finally:
        files.unlock(token)


def test_clone_tree(files: Files, record_folder, make_link):
    source = record_folder / "built"
    target = record_folder / "request"
    files.ensure_folder(source / "nested")
    files.write(source / "nested/output", b"\xff")
    make_link(source / "alias", "nested")
    assert not files.clone_tree(source, source)
    assert not files.clone_tree(source / "absent", target)
    if files.clone_tree(source, target):
        assert files.link_target(target / "alias") == "nested"
        assert files.read_bytes(target / "nested/output") == b"\xff"
        files.write(target / "nested/output", b"changed")
        assert not files.clone_tree(source, target)
        assert files.read_bytes(target / "nested/output") == b"changed"
    else:
        assert not files.exists(target)
    assert files.read_bytes(source / "nested/output") == b"\xff"


def test_touch_and_link(files, record_folder):
    path, link = record_folder / "channel", record_folder / "guide"
    files.touch(path)
    assert files.read_bytes(path) == b""
    files.write(path, "kept")
    files.symlink(link, path.name)
    files.touch(link)
    assert files.link_target(link) == path.name
    assert files.read_text(path) == "kept"
    with pytest.raises(FileError):
        files.symlink(link, "different")


def test_backup_exclusions(marker):
    paths = ["/z", "/café", "/a", "/z"]
    assert marker(False, [])(paths) == paths
    assert marker(True, ["/a", "/z"])(paths) == ["/z", "/a", "/z"]
    assert marker(True, [])(paths) == []


@pytest.mark.parametrize("kind,linked,expected,entry_type", [
    pytest.param("regular", False, True, stat.S_IFREG, id="regular"),
    pytest.param("regular", True, True, stat.S_IFLNK, id="link-to-regular"),
    pytest.param("fifo", False, False, stat.S_IFIFO, id="fifo"),
    pytest.param("socket", False, False, stat.S_IFSOCK, id="socket"),
    pytest.param("fifo", True, False, stat.S_IFLNK, id="link-to-fifo"),
])
def test_regular_file_kind(files: Files, record_folder, make_link, make_special, kind, linked, expected, entry_type):
    target = record_folder / "target"
    if kind == "regular":
        files.write_text(target, "data")
    else:
        make_special(target, kind)
    path = record_folder / "link" if linked else target
    if linked:
        make_link(path, target)
    assert files.exists(path)
    assert not files.info(path).is_dir
    assert is_file(files, path) is expected
    assert stat.S_IFMT(files.link_mode(path)) == entry_type
