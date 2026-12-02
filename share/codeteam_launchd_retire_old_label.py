"""retire_old_label: unload a job's old-prefix copy and remove its plists, for codeteam_launchd.retire_old_label."""

from pathlib import Path

host: object  # a live view of share/codeteam_launchd.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_launchd's behalf


def retire_old_label(label: str, agents: Path, uid: int, *, run=None, sleep=None) -> bool:
    """Boot out the OLD_LABEL_PREFIX job matching the LABEL_PREFIX `label`, leaving `label`'s own job alone.

    Whether or not the bootout worked, every plist in `agents` whose Label is the old label is removed, whatever its
    file name, along with `agents`/<old label>.plist (SPEC-launchd-labels 3.2).

    True when the old job is no longer loaded, False when launchd still has it loaded after a failed bootout.
    Raises ValueError when `label` does not start with LABEL_PREFIX and a dot.
    """
    new_prefix = f"{host.LABEL_PREFIX}."
    if not label.startswith(new_prefix):
        raise ValueError(f"{label!r} does not start with {new_prefix!r}")
    run = run or host.subprocess.run
    old = host.OLD_LABEL_PREFIX + label[len(host.LABEL_PREFIX):]
    target = f"gui/{uid}/{old}"
    booted_out = not host._launchctl(["launchctl", "bootout", target], run).returncode
    (agents / f"{old}.plist").unlink(missing_ok=True)
    for found, path in host.old_prefix_labels(host.OLD_LABEL_PREFIX, agents):
        if found == old:
            path.unlink(missing_ok=True)
    if booted_out:
        return host.wait_for_bootout(target, run=run, sleep=sleep)
    return bool(host._launchctl(["launchctl", "print", target], run).returncode)
