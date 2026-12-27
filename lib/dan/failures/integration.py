"""Step outcomes."""


def step_failed(outcome: str) -> bool:
    return outcome not in ("PASS", "SKIPPED")
