"""old_label: the OLD_LABEL_PREFIX label of a LABEL_PREFIX job, for codeteam_launchd.old_label."""

host: object  # a live view of share/codeteam_launchd.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_launchd's behalf


def old_label(label: str) -> str:
    """`label` with LABEL_PREFIX swapped for OLD_LABEL_PREFIX (SPEC-launchd-labels 3.2).

    Raises ValueError when `label` does not start with LABEL_PREFIX and a dot.
    """
    new_prefix = f"{host.LABEL_PREFIX}."
    if not label.startswith(new_prefix):
        raise ValueError(f"{label!r} does not start with {new_prefix!r}")
    return host.OLD_LABEL_PREFIX + label[len(host.LABEL_PREFIX):]
