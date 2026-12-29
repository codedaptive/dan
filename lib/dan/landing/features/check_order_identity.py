from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from dan.model.policy_fault import PolicyFault


def check_order_identity(found, order: str, *, group: str, parent: str | None, goal: str | None,
                         done_when: str | None, attempt_of: str | None, dependencies: Sequence[str]) -> None:
    """Raise record-exists, naming the differing fields, unless the order found in the policy store is exactly this
    cut."""
    expected = replace(found, order=order, group=group, parent=parent, goal=goal, done_when=done_when,
                       attempt_of=attempt_of, dependencies=tuple(dependencies))
    if differences := expected.differences(found):
        raise PolicyFault("record-exists", f"{order} differs in {', '.join(differences)}")
