# slowest_steps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def slowest_steps(steps: list[dict]) -> str:
    """The three slowest test steps with their run minutes, for the slow-tests texts (R-26)."""
    return ", ".join(f"{s['step']} {s['run_s'] / 60:.1f} min" for s in steps[:3])
