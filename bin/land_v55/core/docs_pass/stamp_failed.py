# stamp_failed: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

class StampFailed(Exception):
    """Why a stamp could not be committed, for the orchestrator's note."""
