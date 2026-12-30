from dataclasses import dataclass
from typing import Self

from dan.model.policy_fault import PolicyFault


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

    @classmethod
    def from_json(cls, entry: object) -> Self:
        match entry:
            case {"id": str(result_id), "name": str(name), "outcome": "pass" | "fail" | "held" as outcome,
                  "revision": str(revision),
                  "scope": str(scope), "at": str(at), "actor": str(actor), "evidence": [*evidence]
                  } if (all(isinstance(item, str) for item in evidence)
                        and isinstance(entry.get("supersedes", ""), str)):
                return cls(result_id, name, outcome, revision, scope, at, actor, tuple(evidence),
                           entry.get("supersedes"))
        raise PolicyFault("unreadable-json")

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
