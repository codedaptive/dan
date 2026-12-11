# slow_tests_note: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def slow_tests_note(head: str, stage_label: str, flag: dict, followup: str) -> str:
    """The orchestrator's NOTE that a landing's tests ran over the limit (R-26)."""
    return (f"SLOW TESTS {head}: {stage_label} tests ran {flag['total_s'] / 60:.1f} min of run time (waits "
            f"excluded, steps side by side counted once; R-35 limit 15); slowest: {slowest_steps(flag['steps'])}; "
            f"{followup}; a flag, not a hold.")
