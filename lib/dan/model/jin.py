"""The proof object in SPEC-jin-2.0 §11. Keep JSON dictionaries and opaque result IDs."""
from typing import NotRequired, TypedDict

from dan.model.jin_refusal import JinRefusal


class TestResult(TypedDict):
    test: str
    result_id: str | None
    outcome: str
    seconds: float | None
    answered: bool
    disputed: bool


class Proof(TypedDict):
    exit: int
    inventory: int | None
    answered: int
    ran: int
    remaining: int
    tests: list[TestResult]
    refusal: str | JinRefusal | None
    findings: list
    feedback: list
    fault: NotRequired[dict]
