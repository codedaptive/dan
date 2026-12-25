"""branch_lines: the patrol's BRANCHES lines."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.model.patrol import BranchLeftovers
    from dan.ports.patrol import PatrolTeam


def branch_lines(t: PatrolTeam, leftovers: BranchLeftovers) -> list[str]:
    """One line each for the branches outside the rule on the heads remote, those on the backup mirror, the legacy
    lane mirrors and the integration branch; a group with no entries gives no line. Each line names at most six
    entries. An unmirrored integration branch stays in the not-mirrored count."""
    if not (leftovers.local or leftovers.remote or leftovers.unmirrored):
        return []
    mirrors = f"refs/backup/{t.m.get('lane_branch_prefix', 'lane/')}"
    integ = t.m.get("integration", "integration")
    integ_names = (integ, f"refs/backup/{integ}")
    integration = [b for b in leftovers.local + leftovers.remote if b in integ_names]
    local = [b for b in leftovers.local if b not in integ_names]
    remote = [b for b in leftovers.remote if b not in integ_names]
    unmirrored = list(leftovers.unmirrored)
    legacy = [b for b in remote if b.startswith(mirrors)]
    backup = [b for b in remote if b.startswith("refs/backup/") and not b.startswith(mirrors)]
    heads = [b for b in remote if not b.startswith("refs/backup/")]
    rest = local + heads + unmirrored
    lines = []
    if rest:
        lines.append(f"BRANCHES: {len(local)} here and {len(heads)} on {t.m.get('heads_remote') or 'origin'} "
                     f"outside the rule, {len(unmirrored)} not mirrored (codeteam branch-audit lists them): "
                     + ", ".join(rest[:6]))
    if backup:
        lines.append(f"BRANCHES: {len(backup)} on {t.m.get('mirror_remote') or 'the backup mirror'} outside the rule "
                     "(codeteam branch-audit lists them): " + ", ".join(backup[:6]))
    if legacy:
        lines.append(f"BRANCHES (legacy lane mirrors): {len(legacy)} {mirrors}* copies from before v5.5, "
                     "kept apart from outside the rule: " + ", ".join(legacy[:6]))
    if integration:
        lines.append(f"BRANCHES (integration): {len(integration)} kept apart from outside the rule: "
                     + ", ".join(integration[:6]))
    return lines
