# codechi:test zit
import json
from contextlib import nullcontext
from types import SimpleNamespace

from dan.integration.batch_landed import _held, _still_ready
from dan.integration.checkout_notice import checkout_notice
from dan.integration.host_reservation import HostReservation
from dan.integration.itest_lock import itest_lock
from dan.integration.keep_stage2_records import keep_stage2_records
from dan.integration.land_one import land_one
from dan.integration.lane_hold_moved import lane_hold_moved
from dan.integration.source_mtimes import source_mtimes


def test_hold_expires_at_deadline(shared_files, tmp_path):
    reservations = HostReservation(tmp_path, ports=SimpleNamespace(files=shared_files, pid=12))
    row = reservations.take("worker-1", 2, "queue", "integration", 20)
    assert reservations.held("worker-1", 139) == row
    assert not reservations.release("worker-1", "other", 139)
    assert reservations.held("worker-1", 140) is None
    assert reservations.release("worker-1", "other", 140)
    assert not shared_files.entries(tmp_path / "host-reservations")


def test_notice_once_per_episode(shared_files, tmp_path):
    notes = []
    path = tmp_path / "marker"
    args = path, ["one", "two"], "abc", "busy\nretry", "12:00", notes.append
    assert checkout_notice(*args, files=shared_files)
    assert not checkout_notice(*args, files=shared_files)
    assert len(notes) == 1 and "busy retry" in notes[0]
    assert json.loads(shared_files.read_text(path))["wos"] == ["one", "two"]


def test_queue_rereads_hold(shared_files, tmp_path):
    path = tmp_path / "entry"
    shared_files.write_text(path, '{"review":"land"}')
    assert _still_ready(shared_files, path)
    shared_files.write_text(path, '{"review":"land","hold":{"by":"lead"}}')
    assert _held(shared_files, path) and not _still_ready(shared_files, path)
    shared_files.remove(path)
    assert not _held(shared_files, path)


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


def test_branch_hold_records_moved_members(shared_files, tmp_path):
    row = {"wo": "a"}
    path = tmp_path / "queued"
    notices, errors = [], []
    team = SimpleNamespace(repo=tmp_path, wo=lambda name: {"branch": name, "zone": "lib"},
                           notify=lambda *args: notices.append(args))
    ports = SimpleNamespace(files=shared_files, clock=shared_files.clock, error=errors.append)
    heads = {"a": "1234567890later", "b": "same"}
    assert lane_hold_moved(team, path, row, [("a", "old"), ("b", "same")],
                           lambda t, zone: zone, lambda repo, name: heads[name], ports=ports)
    assert json.loads(shared_files.read_text(path)) == row
    assert row["hold"]["because"] == "branches moved past their queued tips: a old -> 1234567890"
    assert len(notices) == 1 and notices[0][:2] == ("lib", "NOTE")
    assert errors == ["a: held; branches moved past their queued tips: a old -> 1234567890; land-cancel a, then land a"]


def test_batch_entry_vanishes(shared_files, tmp_path):
    path = tmp_path / "entry"
    shared_files.write_text(path, '{"wo": "one", "review":"land", "integration":"owed"}')
    errors = []

    def batch(team, paths, services):
        services.files.remove(paths[0])
        services.files.read_text(paths[0])

    team = SimpleNamespace(wo_file=lambda wo: tmp_path / wo)
    services = SimpleNamespace(files=shared_files, Lock=nullcontext, prune_queue=lambda t: None,
                               entry_path=lambda t, wo: path, queue_batch=batch, error=errors.append,
                               entry_members=lambda row: [(row["wo"], "tip")], GATE=5)
    assert land_one(team, "one", services) == 5
    assert errors == ["one left the queue without every member landing: sent back"]
