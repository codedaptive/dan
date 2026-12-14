"""One program check of the watchdog’s macOS capacity probe through its production wiring."""
from pathlib import Path


def test_disk_free_gib_on_worktree(monkeypatch):
    root = Path(__file__).resolve().parents[3]
    monkeypatch.syspath_prepend(str(root / "bin"))
    from buildq.wiring import local_ports
    ports = local_ports(root)
    result = ports.rules.free_gib(root, proc=ports.proc)
    assert isinstance(result, float)
    assert result > 0
