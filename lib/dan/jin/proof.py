"""Read §11 without dropping additional fields such as per-test selection reasons."""
from dan.model.errors import JinError
from dan.model.jin import Proof, TestResult


def _valid(row):
    return (isinstance(row, dict) and TestResult.__required_keys__ <= row.keys()
            and isinstance(row["test"], str) and isinstance(row["outcome"], str)
            and (row["result_id"] is None or isinstance(row["result_id"], str))
            and isinstance(row["answered"], bool) and isinstance(row["disputed"], bool)
            and (row["seconds"] is None or type(row["seconds"]) in (float, int))
            and ("not_kept" not in row or _valid_not_kept(row["not_kept"])))


def _valid_not_kept(not_kept):
    return (isinstance(not_kept, dict) and not_kept.get("reason") in ("untracked", "changed")
            and isinstance(not_kept.get("path"), str))


def read_proof(proof: dict) -> Proof:
    exits = (0, 1, 3, 4, 5)
    inventory = proof.get("inventory")
    if (not Proof.__required_keys__ <= proof.keys() or type(proof["exit"]) is not int or proof["exit"] not in exits
            or not all(isinstance(proof[key], list) for key in ("tests", "findings", "feedback"))
            or not all(type(proof[key]) is int and proof[key] >= 0
                       for key in ("ran", "answered", "remaining"))
            or not all(map(_valid, proof["tests"]))
            or (inventory is not None and (type(inventory) is not int or inventory < 0))
            or (proof["exit"] in (0, 1) and not _complete_rows(proof))
            or (proof["exit"] == 0 and (proof["remaining"] or proof["refusal"]))):
        raise JinError("ccjin prove returned an invalid proof")
    return proof


def proved_nothing(proof: Proof) -> bool:
    tests = proof["tests"]
    return not proof["answered"] and bool(tests) and all(row["outcome"] == "skipped" for row in tests)


def _complete_rows(proof):
    rows = proof["tests"]
    skipped = proof.get("skipped")
    skipped = len(skipped) if isinstance(skipped, list) else (skipped if type(skipped) is int else 0)
    pending = [row for row in rows if row["result_id"] is None and row["outcome"] == "unproven"]
    return (len(pending) <= proof["remaining"]
            and proof["ran"] + proof["remaining"] <= len(rows)
            <= proof["answered"] + proof["ran"] + skipped + proof["remaining"])
