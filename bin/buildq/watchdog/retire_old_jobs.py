"""Retire-first for an install (SPEC-launchd-labels 3.2): the old-prefix job of one label, whatever it runs, and the
old-prefix jobs whose plists run one program, whatever their suffix."""
from pathlib import Path

from codeteam_runner_jobs import LABEL_PREFIX, OLD_LABEL_PREFIX

from buildq.watchdog.launchd_retire_old_label import launchd_retire_old_label
from buildq.watchdog.old_prefix_labels import old_prefix_labels


def retire_old_jobs(label: str, program: Path, agents: Path, uid: int) -> str | None:
    """Boot out and remove, first, the old-prefix job of `label`'s own suffix, whatever it runs; then every other
    old-prefix job in agents whose plist runs program, whatever its suffix, each label once. Returns the first old
    label still loaded after its bootout, stopping there, or None when none is.

    Shared's retire_old_label takes the new-prefix label and derives the old one from it, so each old label L is
    passed as LABEL_PREFIX + L's suffix. It removes agents/<L>.plist only, so every found plist of L (under any file
    name, one or several) is removed here too, whether or not the bootout worked (3.2); otherwise it would
    load again at login."""
    found = old_prefix_labels(program, agents)
    for old in dict.fromkeys([OLD_LABEL_PREFIX + label[len(LABEL_PREFIX):], *(name for name, _ in found)]):
        retired = launchd_retire_old_label(LABEL_PREFIX + old[len(OLD_LABEL_PREFIX):], agents, uid)
        for found_label, path in found:
            if found_label == old:
                path.unlink(missing_ok=True)
        if not retired:
            return old
    return None
