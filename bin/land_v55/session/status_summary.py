from __future__ import annotations

from typing import Callable, Protocol

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


class _BranchTeam(Protocol):
    """What status_summary reads of a team (bin/codeteam's Team)."""
    product: str
    base: str
    integration: str
    exchange: str


def status_summary(t: _BranchTeam, ahead: Callable[[str, str], str]) -> str:
    """cmd_status's branch line, called only for a team that is not a lab (a lab's line is cmd_status's own).
    ahead(lo, hi) is cmd_status's count of commits on hi not on lo. Under [land] v55 there is no exchange branch
    (S-39/S-42), so the line gives integration against the base only; off v55 it adds exchange against integration."""
    line = f"{t.product}: {t.integration} is {ahead(t.base, t.integration)} ahead of {t.base}"
    if host.land_v55(t):
        return line
    return f"{line}; {t.exchange} is {ahead(t.integration, t.exchange)} ahead of {t.integration}"
