"""running_lands: the work orders this machine's live lands name now."""
from dan.policy.landing_work_orders import landing_work_orders


def running_lands(proc, manifest):
    """landing_work_orders over this machine's processes now; an empty set when ps cannot be read."""
    from dan.model.errors import ProcessError
    try:
        listing = proc.run(["ps", "-axo", "command="]).text()
    except (OSError, ProcessError):
        return set()
    return landing_work_orders(listing, manifest)
