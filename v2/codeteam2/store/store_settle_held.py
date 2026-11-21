"""Store.settle_held, bound in the class body in store/store.py."""
from collections.abc import Iterable

from .now import now


def settle_held(self, target: str, mids: Iterable[int], note: str) -> list[int]:
    """Mark the target's held rows among mids delivered and return their ids in ascending order.
    Set delivered_at and note without incrementing attempts: the prompt has already been counted."""
    settled = []
    for mid in sorted(mids):
        if self.db.execute("UPDATE messages SET state='delivered', delivered_at=?, note=? "
                           "WHERE id=? AND target=? AND state='held'", (now(), note, mid, target)).rowcount:
            settled.append(mid)
    return settled
