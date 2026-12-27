# codechi:test zit
from types import SimpleNamespace

from dan.integration.host_reservation import HostReservation
from dan.integration.itest_lock import itest_lock
from dan.integration.keep_stage2_records import keep_stage2_records
from dan.integration.source_mtimes import source_mtimes


def test_hold_expires_at_deadline(shared_files, tmp_path):
    reservations = HostReservation(tmp_path, ports=SimpleNamespace(files=shared_files, pid=12))
    row = reservations.take("worker-1", 2, "queue", "integration", 20)
    assert reservations.held("worker-1", 139) == row
    assert not reservations.release("worker-1", "other", 139)
    assert reservations.held("worker-1", 140) is None
    assert reservations.release("worker-1", "other", 140)
    assert not shared_files.entries(tmp_path / "host-reservations")


def test_keep_records(shared_files, tmp_path):
    source = tmp_path / "result"
    shared_files.write_text(source, "payload")
    row = {"step": "check app", "records": [str(source), str(tmp_path / "gone")]}
    kept, = keep_stage2_records(tmp_path, "key", [row], ports=SimpleNamespace(files=shared_files))
    copy = tmp_path / "stage2-records/key/00-check-app-result"
    assert kept["records"] == [str(copy)] and shared_files.read_text(copy) == "payload"
    assert len(row["records"]) == 2


def test_warm_lock_is_nonblocking(shared_files, tmp_path):
    with itest_lock(tmp_path, files=shared_files):
        with itest_lock(tmp_path, files=shared_files, wait=False) as held:
            assert held is False
    with itest_lock(tmp_path, files=shared_files, wait=False) as held:
        assert held is True


def test_clone_timestamps(shared_files, tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    for root, stamp in [(src, 222), (dst, 999)]:
        shared_files.ensure_folder(root / "target")
        for name in ("same", "changed", "target/output"):
            shared_files.write(root / name, root.name if name == "changed" else name)
            shared_files.set_times_ns(root / name, 111, stamp)
    shared_files.symlink(dst / "link", dst / "same")
    shared_files.write(src / "link", "same")
    source_mtimes(src, dst, files=shared_files)
    assert shared_files.info(dst / "same").mtime_ns == 222
    assert shared_files.info(dst / "same").atime_ns == 111
    assert shared_files.info(dst / "changed").mtime_ns == 999
    assert shared_files.info(dst / "target/output").mtime_ns == 999
    assert shared_files.is_link(dst / "link")
