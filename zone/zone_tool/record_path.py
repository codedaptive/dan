"""The path of a test record: the zone suite's, or a keyed run's beside it."""
import hashlib

# The zone suite's test record at the worktree root; the code hash and the cleanliness check skip it.
RECORD = ".test-record.json"


def record_path(root, key=""):
    """The zone suite keeps .test-record.json; a keyed run (one package, a filter)
    keeps its own record beside it."""
    if not key:
        return root / RECORD
    return root / f".test-record-{hashlib.sha256(key.encode()).hexdigest()[:12]}.json"
