"""Run the proof for this worktree and translate it to zone-tool exits."""
from dan.jin.argv import proof_level
from dan.model.errors import GitError, JinError
from dan.zone.ccjin_exit import NO_VERDICT
from dan.zone.is_clean_head import is_clean_head
from dan.zone.jin_proof_base import jin_proof_base
from dan.zone.print_proof import print_proof


def prove(root, *, ports, commit=None):
    level = proof_level(root, ports.env)
    if commit is not None and not is_clean_head(root, commit, ports=ports):
        print(f"ccjin prove needs a clean checkout of {commit}")
        return NO_VERDICT
    print(f"ccjin prove --level {level}", flush=True)
    try:
        base = jin_proof_base(root, ports=ports)
        proof = ports.jin.prove(root, level=level, env=ports.env, **({"base": base} if base else {}))
    except (JinError, GitError, OSError, ValueError) as error:
        print(f"ccjin prove cannot run: {error}")
        return NO_VERDICT
    return print_proof(proof)
