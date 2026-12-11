from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_save_fix", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})

NEW = Path("approvals/C.json")


@pytest.fixture
def state(monkeypatch):
    folder = MagicMock()
    folder.__truediv__ = Mock(return_value=NEW)
    root = MagicMock()
    root.__truediv__ = Mock(return_value=folder)
    team = SimpleNamespace(dir=root)
    monkeypatch.setattr(cl, "approval_record", Mock(return_value={"reviewed": "old-R", "fix": "old-fix\n"}), raising=False)
    # The replaced records: the zone's earlier one and an old-form one at previous; the new path is listed too.
    monkeypatch.setattr(cl, "zone_approvals", Mock(return_value=[(Path("approvals/A.json"), {}), (NEW, {}),
                                                                 (Path("approvals/oldchange.json"), {})]))
    monkeypatch.setattr(cl, "json_or_none", Mock(return_value=None))  # no waiting landing: nothing is kept
    monkeypatch.setattr(cl, "save_record", Mock())
    monkeypatch.setattr(cl, "now", Mock(return_value="time"))
    removed = []
    monkeypatch.setattr(Path, "unlink", lambda path, *, missing_ok=False: removed.append((path, missing_ok)))
    return SimpleNamespace(team=team, removed=removed, folder=folder)


@pytest.mark.parametrize("how, kwargs, prior, expected, check_read", [
    pytest.param("review-fix", {"fix": {"reviewed": "R", "fix": "fix\n", "fix_request": "fix-one", "fix_tip": "F"}}, True,
                 {"commit_id": "C", "zone": "app", "approved": "time", "how": "review-fix", "previous": "A", "reviewed": "R", "fix": "fix\n", "fix_request": "fix-one", "fix_tip": "F"}, False, id="explicit"),
    pytest.param("re-record-fix", {"fix": {"reviewed": "R", "fix": "fix\n", "fix_request": "fix-one", "fix_tip": "F"}}, True,
                 {"commit_id": "C", "zone": "app", "approved": "time", "how": "re-record-fix", "previous": "A", "reviewed": "R", "fix": "fix\n", "fix_request": "fix-one", "fix_tip": "F"}, False, id="rerecord-fix"),
    pytest.param("re-record", {"fix": {"reviewed": "A", "fix": "fix\n", "fix_request": "fix-one", "fix_tip": "F"}}, True,
                 {"commit_id": "C", "zone": "app", "approved": "time", "how": "re-record", "previous": "A", "reviewed": "C", "fix": "fix\n", "fix_request": "fix-one", "fix_tip": "F"}, False, id="move-reviewed"),
    pytest.param("re-record", {}, True,
                 {"commit_id": "C", "zone": "app", "approved": "time", "how": "re-record", "previous": "A", "reviewed": "old-R", "fix": "old-fix\n"}, True, id="carry-fix"),
    pytest.param("review", {}, True,
                 {"commit_id": "C", "zone": "app", "approved": "time", "how": "review", "previous": "A"}, False, id="plain-review"),
    pytest.param("re-record", {}, False,
                 {"commit_id": "C", "zone": "app", "approved": "time", "how": "re-record", "previous": "A"}, False, id="no-fix"),
])
def test_save_approval(state, how, kwargs, prior, expected, check_read):
    if not prior:
        cl.approval_record.return_value = None
    cl.save_approval(state.team, "app", "C", how, "A", **kwargs)
    state.folder.__truediv__.assert_called_once_with("C.json")
    cl.save_record.assert_called_once_with(NEW, expected)
    if check_read:
        cl.approval_record.assert_called_once_with(state.team, "app", "A")
    cl.zone_approvals.assert_called_once_with(state.team, "app", "A")
    assert state.removed == [(Path("approvals/A.json"), True), (Path("approvals/oldchange.json"), True)]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
