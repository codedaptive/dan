"""The name of the one test a batch of steps refused for one could-not-run cause counts as, used by batch_fix_finding and codeteam-land's recheck."""

# The name of the one test a batch of refused steps counts as is this prefix, the cause, then ")".
BATCH = "compile batch ("


def batch_name(cause: str) -> str:
    """The name of the one test a batch of steps refused for cause counts as."""
    return f"{BATCH}{cause})"
