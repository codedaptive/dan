import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.rejection_history_files import RejectionHistoryFiles
from dan.fakes.rejection_history import FakeRejectionHistory


@pytest.fixture(params=["memory", "files"])
def rejection_history(request):
    if request.param == "memory":
        history = FakeRejectionHistory()
        return history, lambda: history
    files = LocalFiles()
    return RejectionHistoryFiles(files), lambda: RejectionHistoryFiles(files)
