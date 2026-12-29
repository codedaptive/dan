# codechi:test zit
import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.rejection_history_files import RejectionHistoryFiles
from dan.fakes.rejection_history import FakeRejectionHistory
from dan.model.order_intent import OrderIntent
from dan.model.rejection import Rejection


@pytest.fixture(params=["memory", "files"])
def rejection_history(request):
    if request.param == "memory":
        history = FakeRejectionHistory()
        return history, lambda: history
    files = LocalFiles()
    return RejectionHistoryFiles(files), lambda: RejectionHistoryFiles(files)


def test_rejection_history_storage_is_separate(tmp_path):
    history = RejectionHistoryFiles(LocalFiles())
    rejection = Rejection("part", "sub-1", "rev-1", ("review",), "2026-01-01")
    intent = OrderIntent("Fix the problem", "lib", None, ())
    assert history.record("part", rejection, intent=intent, team_root=tmp_path) is True
    assert sorted(path.relative_to(tmp_path).as_posix() for path in tmp_path.rglob("*")) == [
        "rejections", "rejections/part.json", "rejections/part.lock"]
