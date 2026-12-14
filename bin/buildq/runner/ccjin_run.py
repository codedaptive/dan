"""Whether a run job belongs to a ccjin team (ccjin_run)."""
from __future__ import annotations

import os
from dan.manifest import reader


def ccjin_run(job: dict) -> bool:
    """True when the job's env has CODETEAM_MANIFEST naming a readable TOML manifest whose `[land] root_files` lists
    "jin.toml", the predicate zone-tool's jin_team uses. A ccjin run writes no test record (ccjin's receipts are the
    record), so the runner settles it by its exit instead. No such variable, a manifest that cannot be read or parsed,
    or no such entry: False."""
    path = (job.get("env") or {}).get("CODETEAM_MANIFEST")
    if not path:
        return False
    try:
        with open(os.path.expanduser(path), "rb") as manifest:
            team = reader.loads(manifest.read())
    except (OSError, ValueError):  # ValueError covers TOMLDecodeError and a manifest that is not UTF-8
        return False
    return reader.uses_jin(team)
