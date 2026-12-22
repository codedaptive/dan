from dan.model.jin import Proof


def proof_cause(proof: Proof) -> str:
    from dan.landing.checks.proof import failures

    if proof["exit"] == 3:
        return f"Jin refused: {proof['refusal']}"
    if failed := failures(proof):
        return f"failing: {', '.join(sorted(failed))}"
    cause = f"Jin exit {proof['exit']}, {proof['remaining']} remaining"
    details = proof["findings"] or proof["feedback"]
    return f"{cause}: {details[0]}" if details else cause
