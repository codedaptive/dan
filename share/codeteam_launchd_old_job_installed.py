"""old_job_installed: whether a job's old-prefix copy has a plist in a folder, for codeteam_launchd.old_job_installed."""

from pathlib import Path

host: object  # a live view of share/codeteam_launchd.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_launchd's behalf


def old_job_installed(label: str, agents: Path) -> bool:
    """True when `agents` holds <old label>.plist, or any plist whose Label is the old label of `label`
    (SPEC-launchd-labels 3.2). Asks launchd nothing.

    Raises ValueError when `label` does not start with LABEL_PREFIX and a dot.
    """
    old = host.old_label(label)
    return (agents / f"{old}.plist").exists() or any(
        found == old for found, _ in host.old_prefix_labels(host.OLD_LABEL_PREFIX, agents))
