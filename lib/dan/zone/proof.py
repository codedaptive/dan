"""Translate a Jin 2 batch or commit proof to zone-tool output and exit codes."""
from dan.model.errors import JinError
from dan.zone.ccjin_exit import NO_CHECKS, NO_VERDICT


def prove(root, *, ports):
    landing = ports.env.get("CODETEAM_LANDING") == "1"
    batches = 0
    while True:
        print("cjin prove", flush=True)
        try:
            proof = ports.cjin.prove(root, env=ports.env)
        except JinError as error:
            print(f"cjin prove cannot run: {error}")
            return NO_VERDICT
        batches += 1
        for row in proof["tests"]:
            print(f"{row['test']}  {row['outcome']}  {row['result_id'] or ''}")
        print("cjin prove: " + ", ".join(f"{key} {proof[key]}" for key in
                                        ("exit", "inventory", "answered", "ran", "remaining")), flush=True)
        code = proof["exit"]
        if code != 5:
            break
        if landing and batches >= 2:
            print("cjin prove: work remains after one repeat (exit 5)")
            return NO_VERDICT
    if code == 0 and not proof["inventory"]:
        print("cjin prove: Jin's inventory has no tests")
        return NO_CHECKS
    if code in (0, 1):
        return code
    if code == 3:
        print(f"cjin prove refused: {proof['refusal']}")
    else:
        print("cjin prove cannot run:", proof["refusal"] or "see cjin's stderr")
    return NO_VERDICT


def proven(root, commit, *, status, ports):
    """Both readers require a nonempty inventory. A missing proof alone is not a test failure."""
    command = "test-status" if status else "commit-record"
    try:
        proof = ports.cjin.proven(root, commit, env=ports.env)
    except JinError as error:
        print(f"{command}: cjin proven cannot answer: {error}")
        return NO_VERDICT
    rows = proof["tests"]
    if status:
        for row in rows:
            print(row["outcome"], row["test"], row["result_id"])
    code = proof["exit"]
    if code not in (0, 1):
        print(f"{command}: cjin proven cannot answer: {proof['refusal'] or f'exit {code}'}")
        return NO_VERDICT
    if code == 0 and proof["inventory"]:
        if not status:
            print(f"proven commit={commit}")
            for row in rows:
                print(" ", row["test"], row["result_id"])
        return 0
    failures = [row for row in rows if row["disputed"] or row["outcome"] in ("fail", "error")]
    if failures:
        if not status:
            print(f"failed commit={commit}")
            for row in failures:
                print(" ", row["test"], row["outcome"], row["result_id"])
        return 1
    print(f"test-status: not proven at {commit}" if status else f"none: no clean unit-group record at {commit}")
    return NO_VERDICT
