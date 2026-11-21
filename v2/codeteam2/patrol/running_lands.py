"""running_lands: the work orders this machine's live lands name now."""
from .landing_work_orders import landing_work_orders


def running_lands(manifest):
    """landing_work_orders over this machine's processes now; an empty set when ps cannot be read."""
    import subprocess
    try:
        listing = subprocess.run(["ps", "-axo", "command="], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    return landing_work_orders(listing, manifest)
