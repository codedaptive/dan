# codechi:test zut
from pathlib import Path

import pytest

from dan.paths.handoff_path import handoff_path


@pytest.mark.parametrize("mode,present,denied,expected,probes", [
    pytest.param("default", ("handoff.md",), None, "reports/handoff.md", (), id="default-legacy-present"),
    pytest.param("read", ("reports/handoff.md", "handoff.md"), None, "reports/handoff.md",
                 ("reports/handoff.md",), id="both-present"),
    pytest.param("read", ("reports/handoff.md",), None, "reports/handoff.md",
                 ("reports/handoff.md",), id="canonical-only"),
    pytest.param("read-write", ("handoff.md",), None, "handoff.md",
                 ("reports/handoff.md", "handoff.md"), id="legacy-only"),
    pytest.param("read", (), None, "reports/handoff.md",
                 ("reports/handoff.md", "handoff.md"), id="neither-present"),
    pytest.param("read", ("handoff.md",), "reports/handoff.md", None,
                 ("reports/handoff.md",), id="canonical-permission-error"),
    pytest.param("read", (), "handoff.md", None,
                 ("reports/handoff.md", "handoff.md"), id="legacy-permission-error"),
])
def test_handoff_path(monkeypatch, mode, present, denied, expected, probes):
    ledger = Path("ledger")
    files = {ledger / name: "old content" for name in present}
    original = files.copy()
    calls = []
    error = PermissionError("denied")

    def exists(path):
        calls.append(path)
        if denied is not None and path == ledger / denied:
            raise error
        return path in files

    monkeypatch.setattr(Path, "exists", exists)
    if denied is not None:
        with pytest.raises(PermissionError) as raised:
            handoff_path(ledger, read_exists=exists)
        assert raised.value is error
    elif mode == "default":
        assert handoff_path(ledger) == ledger / expected
    else:
        assert handoff_path(ledger, read_exists=exists) == ledger / expected
        if mode == "read-write":
            assert handoff_path(ledger) == ledger / "reports/handoff.md"
    assert calls == [ledger / name for name in probes]
    assert files == original
