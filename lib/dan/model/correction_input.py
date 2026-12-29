from dataclasses import asdict, dataclass

from dan.model.rejection import Rejection


@dataclass(frozen=True)
class CorrectionInput:
    root: str
    submission_id: str
    attempt_of: str | None
    revision: str
    threshold: int
    history: tuple[Rejection, ...]

    def to_json(self) -> dict:
        history = [{name: value for name, value in asdict(item).items() if name != "order" and value is not None}
                   | {"evidence": list(item.evidence)} for item in self.history]
        return {"root": self.root, "submission_id": self.submission_id, "attempt_of": self.attempt_of,
                "revision": self.revision, "threshold": self.threshold, "history": history}
