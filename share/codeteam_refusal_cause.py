"""A step's could-not-run refusal cause and the compile batch test name it counts under, used by batch_fix_finding;
codeteam-land's recheck (apply_recheck_findings) still keeps its own copy."""

# codeteam-land's tool check prints this, then the reason, as the last line of a check its tool could not run.
COULD_NOT_RUN = "the check could not run:"
# The name of the one test a batch of refused steps counts as is this prefix, the cause, then ")".
BATCH = "compile batch ("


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


def batch_name(cause: str) -> str:
    """The name of the one test a batch of steps refused for cause counts as."""
    return f"{BATCH}{cause})"
