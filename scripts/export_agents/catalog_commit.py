"""catalog_commit: the commit the catalog is at, for manifest.json and each agent's generated line."""
import subprocess
from pathlib import Path


def catalog_commit(catalog: Path) -> str | None:
    """Returns `git rev-parse HEAD` in the catalog folder, or None when it is not in a git repository."""
    run = subprocess.run(["git", "-C", str(catalog), "rev-parse", "HEAD"], capture_output=True, text=True)
    return run.stdout.strip() if run.returncode == 0 else None
