"""Run the proof for this worktree and translate it to zone-tool exits."""
from dan.jin.argv import proof_level
from dan.model.errors import JinError
from dan.zone.ccjin_exit import NO_VERDICT


def prove(root, *, ports, commit=None):
    level = proof_level(root, ports.env)
    if commit is not None and (ports.git.resolve(str(root)) != commit or ports.git.status(str(root), untracked="normal")):
        print(f"ccjin prove needs a clean checkout of {commit}")
        return NO_VERDICT
    print(f"ccjin prove --level {level}", flush=True)
    try:
        proof = ports.jin.prove(root, level=level, env=ports.env)
    except JinError as error:
        print(f"ccjin prove cannot run: {error}")
        return NO_VERDICT
    for row in proof["tests"]:
        print(f"{row['test']}  {row['outcome']}  {row['result_id'] or ''}")
    print("ccjin prove: " + ", ".join(f"{key} {proof[key]}" for key in
                                    ("exit", "inventory", "answered", "ran", "remaining")), flush=True)
    code = proof["exit"]
    if code in (0, 1):
        return code
    if code == 5:
        print(f"Work remains in {root}. Run ccjin prove --level {level} there "
              "until it no longer exits 5, then submit again.")
        return NO_VERDICT
    reason = "refused" if code == 3 else "cannot run"
    print(f"ccjin prove {reason}: {proof['refusal'] or proof['findings']}")
    return NO_VERDICT
