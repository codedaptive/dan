"""Retire-first for an install (SPEC-launchd-labels 3.2): the old-prefix job of one label, whatever it runs, and the
old-prefix jobs whose plists run one program, whatever their suffix."""
from pathlib import Path

from codeteam_runner_jobs import LABEL_PREFIX, OLD_LABEL_PREFIX

from buildq.watchdog.launchd_old_prefix_labels import launchd_old_prefix_labels
from buildq.watchdog.launchd_retire_old_label import launchd_retire_old_label


def retire_old_jobs(label: str, program: Path, agents: Path, uid: int) -> str | None:
    """Boot out and remove, first, the old-prefix job of `label`'s own suffix, whatever it runs; then every other
    old-prefix job in agents whose plist runs program, whatever its suffix, each label once. Returns the first old
    label still loaded after its bootout, stopping there, or None when none is.

    Shared's retire_old_label takes the new-prefix label and derives the old one from it, so each old label L is
    passed as LABEL_PREFIX + L's suffix. It removes every plist in agents whose Label is L, whatever its file name,
    and agents/<L>.plist, whether or not the bootout worked (3.2), so none loads again at login."""
    found = launchd_old_prefix_labels(program, agents)
    for old in dict.fromkeys([OLD_LABEL_PREFIX + label[len(LABEL_PREFIX):], *(name for name, _ in found)]):
        if not launchd_retire_old_label(LABEL_PREFIX + old[len(OLD_LABEL_PREFIX):], agents, uid):
            return old
    return None
