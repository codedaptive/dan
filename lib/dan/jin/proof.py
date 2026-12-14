"""Read §11 without dropping additional fields such as per-test selection reasons."""
from dan.model.errors import JinError
from dan.model.jin import Proof, TestResult


def _valid(row):
    return (isinstance(row, dict) and TestResult.__required_keys__ <= row.keys()
            and isinstance(row["test"], str) and isinstance(row["outcome"], str)
            and (row["result_id"] is None or isinstance(row["result_id"], str))
            and isinstance(row["answered"], bool) and isinstance(row["disputed"], bool)
            and (row["seconds"] is None or type(row["seconds"]) in (float, int)))


def read_proof(verb: str, proof: dict) -> Proof:
    exits = (0, 1, 4) if verb == "proven" else (0, 1, 3, 4, 5)
    if (not Proof.__required_keys__ <= proof.keys() or type(proof["exit"]) is not int or proof["exit"] not in exits
            or not all(isinstance(proof[key], list) for key in ("tests", "findings", "feedback"))
            or not all(type(proof[key]) is int and proof[key] >= 0
                       for key in ("inventory", "ran", "answered", "remaining"))
            or not all(map(_valid, proof["tests"]))
            or (verb == "proven" and proof["ran"])
            or (proof["exit"] == 0 and (proof["remaining"] or proof["refusal"]))):
        raise JinError(f"cjin {verb} returned an invalid proof")
    return proof
