"""running_lands: the work orders this machine's live lands name now."""
from dan.model.errors import ProcessError
from dan.policy.landing_work_orders import landing_work_orders

PS_TIMEOUT_S = 10


def running_lands(proc, manifest) -> frozenset[str]:
    """landing_work_orders over this machine's processes now. Raises ProcessError when ps cannot start, exits nonzero
    or runs past PS_TIMEOUT_S."""
    result = proc.run(["ps", "-axo", "command="], timeout=PS_TIMEOUT_S)
    if result.returncode:
        raise ProcessError(f"ps exited {result.returncode}")
    return frozenset(landing_work_orders(result.text(), manifest))
