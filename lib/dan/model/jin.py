"""The proof object in SPEC-jin-2.0 §11. Keep JSON dictionaries and opaque result IDs."""
from typing import Literal, NotRequired, TypedDict


class NotKept(TypedDict):
    reason: Literal["untracked", "changed"]
    path: str


class TestResult(TypedDict):
    test: str
    result_id: str | None
    outcome: str
    seconds: float | None
    answered: bool
    disputed: bool
    not_kept: NotRequired[NotKept]


class Proof(TypedDict):
    exit: int
    inventory: int | None
    answered: int
    ran: int
    remaining: int
    tests: list[TestResult]
    refusal: str | None
    findings: list
    feedback: list
