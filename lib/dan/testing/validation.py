"""Isolated landing validation inputs over the shared fakes."""
import sys
from contextlib import nullcontext
from functools import partial
from itertools import count
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.release_build import ReleaseBuild
from dan.testing.landing_folders import refuse
from dan.testing.landing_open_orders import MemoryOpenOrders


def validation_inputs(**jobs):
    """Only the sibling jobs relevant to the rule under test are supplied."""
    clock = FakeClock()
    root = Path("/checkout")
    home = Path("/home/user")
    files = FakeFiles(root, home, clock=clock, home=home)
    inputs = SimpleNamespace(emit=print, stderr=lambda: sys.stderr, environment=dict, die=refuse, clock=clock, files=files, proc=FakeProc(clock, files=files), home=home,
                             stdout=print, diagnostic=partial(print, file=sys.stderr),
                             root=root, stage_sequence=count(), reservation_said=set(), pid=42, uid=501,
                             own=str(root / "bin/codeteam-own"), **jobs)
    vars(inputs).setdefault("jin_operation", lambda identity: nullcontext())
    vars(inputs).setdefault("open_orders", MemoryOpenOrders(inputs))
    return inputs


class HotfixTestedStandIn:
    def __init__(self, tested: set[str]):
        self.tested = tested

    def hotfix_tested(self, repo: Path, commit: str) -> bool:
        return commit in self.tested


class ReleaseBuildsStandIn:
    def __init__(self, builds: dict[str, ReleaseBuild]):
        self.builds = builds

    def release_build(self, repo: Path, commit: str) -> ReleaseBuild:
        return self.builds.get(commit, ReleaseBuild("none", ""))


class ReleasePublisherStandIn:
    def __init__(self, failures: int = 0) -> None:
        self.cleared: list[tuple[Path, str]] = []
        self.failures = failures

    def clear_prerelease(self, repo: Path, tag: str) -> None:
        if self.failures:
            self.failures -= 1
            raise OSError(f"clearing {tag} failed")
        self.cleared.append((repo, tag))
