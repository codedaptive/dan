from dan.model.jin import Proof


def unproven(proof: Proof, names: set[str]) -> bool:
    return proof["exit"] not in (0, 1) or bool(proof["exit"] and (proof["remaining"] or not names))
