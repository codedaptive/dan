from __future__ import annotations


class RunnerSettledChild:
    """Runner's care of a child it still has, started or adopted, after the child's job settled: hang-watched and
    counted as busy until it exits, then forgotten."""

    def has_child(self, ticket: str) -> bool:
        return ticket in self.children or ticket in self.adopted

    def adopt(self, job: dict) -> None:
        """Keeps what a live job this runner did not start needs once it settles: the fields that identify its pid,
        and its hang settings, since settling clears the job's env."""
        ticket = job["ticket"]
        if self.has_child(ticket):
            return
        self.hang_settings[ticket] = self.ports.rules.settings(job.get("env") or {})
        self.adopted[ticket] = {name: job.get(name) for name in ("pid", "kind", "started", "fallback", "pid_stamp")}

    def reconcile_settled(self, job: dict, table: dict[int, tuple[int, float]]) -> None:
        """The child's pid comes from the runner, since the settled job's file may lack it."""
        ticket = job["ticket"]
        job = job | ({"pid": self.children[ticket]} if ticket in self.children else self.adopted[ticket])
        if self.ended(job)[0]:
            self.forget_child(ticket)
            return
        self.watch_hang(job, table)

    def child_alive(self) -> bool:
        return any(not self.ended({"ticket": ticket} | self.adopted.get(ticket, {}))[0]
                   for ticket in (*self.children, *self.adopted))

    def forget_child(self, ticket: str) -> None:
        for kept in (self.children, self.adopted, self.exits, self.watches, self.hang_settings, self.log_sizes,
                     self.stops):
            kept.pop(ticket, None)
