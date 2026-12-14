import pytest

from dan.jin.receipts import receipt_proof
from dan.model.errors import JinError


def test_legacy_exits():
    for code, expected in ((1, 1), (2, 3), (3, 4), (4, 1), (5, 1), (6, 1), (7, 1)):
        answer = receipt_proof({"exit": code, "checks": []}, running=True)
        assert answer["exit"] == expected and not answer["remaining"]
        assert bool(answer["refusal"]) == (expected in (3, 4))
    stale = {"id": "example", "verdict": "unproven", "receipt": "old"}
    proof = receipt_proof({"exit": 6, "checks": [stale]}, running=False)
    assert proof["tests"][0]["result_id"] is None and not proof["answered"]


def test_batch():
    from dan.jin.proof import read_proof

    batch = {"exit": 5, "inventory": 1, "answered": 0, "ran": 0, "remaining": 1, "tests": [], "refusal": None,
                 "findings": ["gap"], "feedback": [{"kind": "deep", "recommendation": None}]}
    assert read_proof("prove", batch) == batch
    for verb, invalid in (("proven", batch), ("prove", batch | {"exit": 0}), ("prove", batch | {"tests": [{}]})):
        with pytest.raises(JinError):
            read_proof(verb, invalid)
