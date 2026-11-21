#!/usr/bin/env python3
"""codeteam-land's Lock closes its lock file when the block ends, also when the block raises (Orc-Codeteam-jj #4419,
D500: __exit__ only unlocked, so every `with Lock(team):` left an open file, one per pass of queue-run's loop). A unit
test (rule 11): the team is a fake whose folder is a temp folder; flock is real on that one file."""
import fcntl
import importlib.machinery
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HOME = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl", str(HOME / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader("cl", loader)
cl = importlib.util.module_from_spec(spec)
loader.exec_module(cl)


def free(path: Path) -> bool:
    """True when another open file can take the lock at once."""
    with open(path, "w") as other:
        try:
            fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        fcntl.flock(other, fcntl.LOCK_UN)
        return True


@pytest.mark.parametrize("raises", [False, True], ids=["normal", "exception"])
def test_lock_closes(tmp_path, raises):
    team = SimpleNamespace(dir=tmp_path)
    if raises:
        with pytest.raises(RuntimeError):
            with cl.Lock(team) as held:
                raise RuntimeError("boom")
    else:
        with cl.Lock(team) as held:
            assert not free(team.dir / "lock")
    assert held.f.closed
    assert free(team.dir / "lock")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
