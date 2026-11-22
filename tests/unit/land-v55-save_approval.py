from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_save_fix", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def state(monkeypatch):
    folder = MagicMock()
    folder.__truediv__ = Mock(return_value=Path("approvals/id.json"))
    root = MagicMock()
    root.__truediv__ = Mock(return_value=folder)
    team = SimpleNamespace(dir=root)
    monkeypatch.setattr(cl, "approval_record", Mock(return_value={"reviewed": "old-R", "fix": "old-fix\n"}), raising=False)
    monkeypatch.setattr(cl, "save_record", Mock())
    monkeypatch.setattr(cl, "now", Mock(return_value="time"))
    return team


@pytest.mark.parametrize("how, kwargs, prior, expected, check_read", [
    pytest.param("review-fix", {"reviewed": "R", "fix": "fix\n"}, True,
                 {"change_id": "id", "commit_id": "C", "approved": "time", "how": "review-fix", "previous": "A", "reviewed": "R", "fix": "fix\n"}, False, id="explicit"),
    pytest.param("re-record", {}, True,
                 {"change_id": "id", "commit_id": "C", "approved": "time", "how": "re-record", "previous": "A", "reviewed": "old-R", "fix": "old-fix\n"}, True, id="carry-fix"),
    pytest.param("review", {}, True,
                 {"change_id": "id", "commit_id": "C", "approved": "time", "how": "review", "previous": "A"}, False, id="plain-review"),
    pytest.param("re-record", {}, False,
                 {"change_id": "id", "commit_id": "C", "approved": "time", "how": "re-record", "previous": "A"}, False, id="no-fix"),
])
def test_save_approval(state, how, kwargs, prior, expected, check_read):
    if not prior:
        cl.approval_record.return_value = None
    cl.save_approval(state, "id", "C", how, "A", **kwargs)
    cl.save_record.assert_called_once_with(Path("approvals/id.json"), expected)
    if check_read:
        cl.approval_record.assert_called_once_with(state, "id")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
