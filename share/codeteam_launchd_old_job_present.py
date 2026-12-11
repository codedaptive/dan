"""old_job_present: whether a job's old-prefix copy is installed or loaded, for codeteam_launchd.old_job_present."""

from pathlib import Path

host: object  # a live view of share/codeteam_launchd.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_launchd's behalf


def old_job_present(label: str, agents: Path, uid: int, *, run=None) -> bool:
    """True when the old-prefix copy of `label` is installed in `agents` (old_job_installed) or, failing that, when
    launchctl print finds it loaded in gui/`uid` (SPEC-launchd-labels 3.2). launchctl runs only when no plist answers.

    Raises ValueError when `label` does not start with LABEL_PREFIX and a dot, before running anything.
    """
    if host.old_job_installed(label, agents):
        return True
    run = run or host.subprocess.run
    return not host._launchctl(["launchctl", "print", f"gui/{uid}/{host.old_label(label)}"], run).returncode
