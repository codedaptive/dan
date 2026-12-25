from collections.abc import Mapping
from dataclasses import dataclass, field

from dan.model.agent_role import agent_role
from dan.model.allows import allows
from dan.model.memory_access import memory_access


@dataclass(frozen=True)
class MemoryCheckTable:
    seat: str | None = "orc"
    seats: Mapping[str, str] = field(default_factory=lambda: {"orc": "repo-orchestrator"})
    access: Mapping[str, Mapping[str, object]] = field(default_factory=lambda: {
        "repo-orchestrator": {"repo": "read-write", "central": "read-write", "handoff": "team"},
    })
    manifest: str = "/fake/team.toml"
    narrowing: Mapping[str, Mapping[str, str]] = field(default_factory=dict)

    def __call__(
        self, scope: str, kind: str, action: str, *, target: str | None = None, agent: str | None = None,
    ) -> str | None:
        if self.seat is None or self.seat not in self.seats:
            return f"seat {self.seat} has no role in {self.manifest}"
        if action not in ("read", "read-write"):
            return f"unknown action {action} for {kind} in {scope}: use read or read-write"
        role = self.seats[self.seat]
        own = target is None or target == self.seat
        caller = f"{self.seat} ({role})"
        narrow = {role: self.narrowing.get(self.seat, {})}
        if agent is None:
            granted = memory_access(self.access, role, kind, scope, own=own, narrow=narrow, session=True)
        else:
            caller += f" as {agent}"
            resolved = agent_role(agent, self.access)
            if resolved is None:
                return (f"{caller}: agent {agent} has no role in {self.manifest}: "
                        f"looked for [memory-access.{agent}]")
            granted = memory_access(
                self.access, resolved, kind, scope, own=own, parent=role, narrow=narrow, session=False,
            )
        if not allows(granted, action):
            return (f"{caller} cannot use {action} for {kind} in {scope}: "
                    f"[memory-access.{role}] in {self.manifest} grants {granted}")
        if target is not None and target not in self.seats:
            return f"{target} is not a seat in {self.manifest}"
        return None
