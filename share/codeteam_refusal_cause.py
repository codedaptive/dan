"""A step's could-not-run refusal cause, used by batch_fix_finding and codeteam-land's recheck."""

# codeteam-land's tool check prints this, then the reason, as the last line of a check its tool could not run.
COULD_NOT_RUN = "the check could not run:"


def refusal_cause(step: dict) -> str | None:
    """The text from the could-not-run marker to the end of the last tail line holding it, stripped; None if none.
    Causes come from non-passing steps only: a passing step (a queue-run "outcome" of "PASS", or a recheck "result"
    of "pass") gives None whatever its tail holds."""
    if step.get("outcome") == "PASS" or step.get("result") == "pass":
        return None
    for line in reversed(step.get("tail") or []):
        if COULD_NOT_RUN in line:
            return line[line.index(COULD_NOT_RUN):].strip()
    return None
