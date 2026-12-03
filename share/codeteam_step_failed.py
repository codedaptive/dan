"""Whether a step failed, by land's rule (bin/land_v55/core/landing/step_failed.py): any outcome but "PASS" or
"SKIPPED" fails. SKIPPED is zone-tool's exit 8, no check to run: the step neither fails nor proves.
"""


def step_failed(outcome: str) -> bool:
    return outcome not in ("PASS", "SKIPPED")
