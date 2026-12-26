from __future__ import annotations


class RunnerSettledChild:
    """Runner's care of a child it still has after the child's job settled: hang-watched and counted as busy until it
    exits, then forgotten."""

    def reconcile_settled(self, job: dict, table: dict[int, tuple[int, float]]) -> None:
        """The child's pid comes from the runner, since the settled job's file may lack it."""
        ticket = job["ticket"]
        if self.ended(job)[0]:
            self.forget_child(ticket)
            return
        self.watch_hang(job | {"pid": self.children[ticket]}, table)

    def child_alive(self) -> bool:
        return any(not self.ended({"ticket": ticket})[0] for ticket in self.children)

    def forget_child(self, ticket: str) -> None:
        for kept in (self.children, self.exits, self.watches, self.hang_settings, self.log_sizes, self.stops):
            kept.pop(ticket, None)
