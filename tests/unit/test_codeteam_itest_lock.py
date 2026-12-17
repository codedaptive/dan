# codechi:test zit
from dan.integration.itest_lock import itest_lock


def test_lock_is_exclusive_until_context_exits(tmp_path, shared_files):
    lock = tmp_path / "itest.lock"
    with itest_lock(tmp_path, files=shared_files):
        assert shared_files.lock(lock, timeout=0) is None
    token = shared_files.lock(lock, timeout=0)
    assert token is not None
    shared_files.unlock(token)
