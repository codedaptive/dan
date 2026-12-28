from dataclasses import dataclass


@dataclass(frozen=True)
class PolicyResult:
    id: str
    name: str
    outcome: str
    revision: str
    scope: str
    at: str
    actor: str
    evidence: tuple[str, ...]
    supersedes: str | None = None

    def to_json(self) -> dict:
        result = {
            "id": self.id,
            "name": self.name,
            "outcome": self.outcome,
            "revision": self.revision,
            "scope": self.scope,
            "at": self.at,
            "actor": self.actor,
            "evidence": list(self.evidence),
        }
        if self.supersedes is not None:
            result["supersedes"] = self.supersedes
        return result
