from dataclasses import dataclass


@dataclass(frozen=True)
class RetireOutcome:
    text: str
    filed: bool = True
    settled: bool = False
    still_active: bool = False

    @classmethod
    def from_timeline(cls, failed: str, kind: str, fact_id: str, reply: dict) -> "RetireOutcome":
        facts = reply.get("data", {}).get("facts", [])
        target = next((fact for fact in facts if fact.get("fact_id") == fact_id), None)
        if target is None:
            return cls(f"{failed}; the outcome is unknown: read-back: fact {fact_id} not found")
        state = target.get("state")
        complete = reply.get("meta", {}).get("completeness") == "complete"
        if state == "active":
            return cls(
                f"{failed};{' the outcome is unknown and' if kind == 'timeout' else ''} fact {fact_id} is still active",
                still_active=complete,
            )
        if state not in ("withdrawn", "retired"):
            return cls(f"{failed}; the outcome is unknown: read-back: fact {fact_id} is {state}")
        if not complete:
            return cls(f"{failed}; the outcome is unknown: read-back: incomplete; fact {fact_id} is {state}")
        return cls(failed, settled=True)
