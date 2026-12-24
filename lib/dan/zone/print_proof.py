from dan.model.jin import Proof
from dan.zone.ccjin_exit import NO_VERDICT


def print_proof(proof: Proof) -> int:
    for row in proof["tests"]:
        print(f"{row['test']}  {row['outcome']}  {row['result_id'] or ''}")
    print("ccjin prove: " + ", ".join(f"{key} {proof[key]}" for key in
                                    ("exit", "inventory", "answered", "ran", "remaining")), flush=True)
    code = proof["exit"]
    if code in (0, 1):
        return code
    detail = proof["refusal"] or proof["findings"]
    if code == 5:
        print(f"Jin could not answer: {detail}")
    else:
        print(f"ccjin prove {'refused' if code == 3 else 'cannot run'}: {detail}")
    return NO_VERDICT
