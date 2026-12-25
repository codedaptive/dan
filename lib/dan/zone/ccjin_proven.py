"""test-status on a Jin team: Jin's answer for the code now, read from its records; it starts no run."""
from dan.jin.argv import proof_level
from dan.model.errors import JinError
from dan.zone.ccjin_exit import NO_VERDICT
from dan.zone.is_clean_head import is_clean_head
from dan.zone.nameless_lane import nameless_lane
from dan.zone.proof_zone import proof_zone


def ccjin_proven(root, args, *, ports):
    if args and not is_clean_head(root, args[0], ports=ports):
        print(f"test-status: ccjin proven answers only for HEAD on a clean tree, not {args[0]}")
        return NO_VERDICT
    if not args and nameless_lane(ports=ports):
        return NO_VERDICT
    try:
        answer = ports.jin.proven(root, level=proof_level(root, ports.env), zone=proof_zone(ports=ports),
                                  env=ports.env)
    except JinError as error:
        print(f"ccjin proven cannot answer: {error}")
        return NO_VERDICT
    print("proven" if answer["exit"] == 0 else "not proven")
    for line in (*answer.get("receipts", ()), *answer.get("findings", ())):
        print(line)
    return answer["exit"]
