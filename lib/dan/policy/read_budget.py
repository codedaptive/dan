from collections.abc import Iterator
from contextlib import contextmanager

from dan.policy.read_deferred import ReadDeferred


class ReadBudget:
    """The bytes of helper transcripts the loop may read in one tick. take(size) spends size and answers True when it
    is empty, fits in what is left, or comes when nothing has been spent since the last reset; inside judgment(), the
    first read of the tick that does not fit also goes ahead (one overdraft a tick, so every tick makes progress).
    Otherwise it spends nothing, counts one deferral and answers False. A read never spends more than the limit, so a
    tick reads at most the limit plus one read. The tails a judgment read are kept (pay, paid) until that judgment
    finishes, so a judgment deferred part way resumes on a later tick without reading them again. reset() makes the
    whole limit available again; the deferral count only grows."""

    KEY = "read_budget"
    TICK_BYTES = 16_000_000

    def __init__(self, limit: int = TICK_BYTES):
        self.limit = limit
        self.left = limit
        self.deferrals = 0
        self.overdrawn = False
        self.paying = None
        self.kept = {}

    def reset(self) -> None:
        self.left = self.limit
        self.overdrawn = False

    def _overdraw(self) -> bool:
        if self.paying is None or self.overdrawn:
            return False
        self.overdrawn = True
        return True

    def take(self, size: int) -> bool:
        if size == 0 or size <= self.left or self.left == self.limit or self._overdraw():
            self.left -= min(size, self.limit)
            return True
        self.deferrals += 1
        return False

    def give(self, size: int) -> int:
        """As much of size as is left (inside a judgment, up to the limit as the tick's one overdraft), spent; a part
        short of size counts one deferral."""
        room = max(self.left, 0)
        given = min(size, self.limit) if size > room and self._overdraw() else min(size, room)
        self.left -= given
        if given < size:
            self.deferrals += 1
        return given

    @staticmethod
    def _of(reads: dict | None) -> "ReadBudget | None":
        return None if reads is None else reads.get(ReadBudget.KEY)

    @staticmethod
    def charge(reads: dict | None, size: int) -> bool:
        """take(size) on the budget kept in reads under KEY; True when reads is None or holds no budget."""
        budget = ReadBudget._of(reads)
        return True if budget is None else budget.take(size)

    @staticmethod
    def require(reads: dict | None, size: int) -> None:
        """charge(reads, size), raising ReadDeferred when it is refused."""
        if not ReadBudget.charge(reads, size):
            raise ReadDeferred(size)

    @staticmethod
    def grant(reads: dict | None, size: int) -> int:
        """give(size) on the budget kept in reads under KEY; all of size when reads is None or holds no budget."""
        budget = ReadBudget._of(reads)
        return size if budget is None else budget.give(size)

    @staticmethod
    def defer(reads: dict | None, what: object) -> None:
        """Count one deferral on the budget kept in reads (a read that failed) and raise ReadDeferred."""
        budget = ReadBudget._of(reads)
        if budget is not None:
            budget.deferrals += 1
        raise ReadDeferred(what)

    @staticmethod
    def fail(reads: dict | None, key: object, signature: object) -> None:
        """A read of key at signature failed. The first failure at that signature defers (defer); a repeat at the
        same signature returns, so the caller judges from no records and a read that keeps failing cannot defer
        every round. With reads None it returns."""
        if reads is None:
            return
        failed = reads.setdefault("read_failed", {})
        if failed.get(key) == signature:
            return
        failed[key] = signature
        ReadBudget.defer(reads, key)

    @staticmethod
    def read_ok(reads: dict | None, key: object) -> None:
        """A read of key succeeded: forget an earlier failure of it, so a later failure defers again."""
        if reads is not None:
            reads.get("read_failed", {}).pop(key, None)

    @staticmethod
    def paid(reads: dict | None, key: object, signature: object) -> object | None:
        """What a judgment deferred part way already read for key at signature, or None."""
        budget = ReadBudget._of(reads)
        held = None if budget is None else budget.kept.get(key)
        if held is None or held[0] != signature:
            return None
        if budget.paying is not None:
            budget.paying.add(key)
        return held[1]

    @staticmethod
    def pay(reads: dict | None, key: object, signature: object, value: object) -> None:
        """Keep what the open judgment read for key at signature until that judgment finishes."""
        budget = ReadBudget._of(reads)
        if budget is not None and budget.paying is not None:
            budget.kept[key] = signature, value
            budget.paying.add(key)

    @staticmethod
    @contextmanager
    def judgment(reads: dict | None) -> Iterator[None]:
        """One judgment's reads, on the budget kept in reads, as the class says; when it finishes with no deferral,
        what it read is dropped, and when a read in it was deferred (raised or caught inside) it is kept. A judgment
        inside another is part of it."""
        budget = ReadBudget._of(reads)
        if budget is None or budget.paying is not None:
            yield
            return
        budget.paying = set()
        before = budget.deferrals
        try:
            yield
            if budget.deferrals == before:
                for key in budget.paying:
                    budget.kept.pop(key, None)
        finally:
            budget.paying = None

    @staticmethod
    def deferred(reads: dict | None) -> int:
        """The deferral count of the budget kept in reads; 0 when there is none."""
        budget = ReadBudget._of(reads)
        return 0 if budget is None else budget.deferrals
