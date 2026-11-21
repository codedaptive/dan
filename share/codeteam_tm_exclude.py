"""exclude: mark each folder, then tmutil for any the API refused, for codeteam_tm.exclude."""
from __future__ import annotations

host: object  # a live view of share/codeteam_tm.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_tm's behalf


def exclude(paths: host.Iterable[host.Path]) -> int:
    """Mark each folder (sticky; `mark`, then `tmutil addexclusion` for any the API refused, a batch per call); returns
    how many were given. Best effort: Time Machine's answer never stops the caller. Nothing to do on other systems."""
    paths = [str(p) for p in paths]
    if not paths or host.platform.system() != "Darwin":
        return 0
    left = host.mark(paths)
    for i in range(0, len(left), host.BATCH):
        try:
            host.subprocess.run(["tmutil", "addexclusion", *left[i:i + host.BATCH]], capture_output=True, timeout=120)
        except (OSError, host.subprocess.SubprocessError):
            return len(paths) - len(left) + i
    return len(paths)
