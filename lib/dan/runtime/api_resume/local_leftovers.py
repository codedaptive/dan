from __future__ import annotations

from dan.manifest.landing import landing


def local_leftovers(t, local, ok) -> list[str]:
    """The local branches outside the rule (not ok), sorted, for branch_leftovers; a landing team's zone/<zone> is
    never one: its landing script moves those."""
    lands = landing(t)
    return sorted(b for b in local if not ok(b) and not (lands and b.startswith("zone/")))
