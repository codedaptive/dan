"""Isolated landing validation inputs over the shared fakes."""
import sys
from functools import partial
from itertools import count
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.fakes.promotion import FakePolicy
from dan.testing.landing_folders import refuse


def validation_inputs(**jobs):
    """Only the sibling jobs relevant to the rule under test are supplied."""
    clock = FakeClock()
    root = Path("/checkout")
    home = Path("/home/user")
    files = FakeFiles(root, home, clock=clock, home=home)
    return SimpleNamespace(emit=print, stderr=lambda: sys.stderr, environment=dict, die=refuse, clock=clock, files=files, proc=FakeProc(clock, files=files), home=home,
                           stdout=print, diagnostic=partial(print, file=sys.stderr),
                           root=root, stage_sequence=count(), reservation_said=set(), pid=42, uid=501,
                           own=str(root / "bin/codeteam-own"), **{"promotion": FakePolicy([]), **jobs})
