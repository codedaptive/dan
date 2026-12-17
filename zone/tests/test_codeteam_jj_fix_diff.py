# codechi:test rit
import pytest


@pytest.mark.parametrize("reviewed,fix", [("", "F"), ("R", "")], ids=["empty-reviewed", "empty-fix"])
def test_fix_diff_rejects_empty_revision(flow, reviewed, fix, monkeypatch):
    monkeypatch.setattr(flow, "resolve_revision", pytest.fail)
    monkeypatch.setattr(flow.git, "diff_text", pytest.fail)
    with pytest.raises(ValueError):
        flow.fix_diff("folder", reviewed, fix)
