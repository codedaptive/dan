"""_recorded: the change ID in a zone's squash record, for codeteam_jj._recorded."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _recorded(state):
    # The change ID in the zone's S-2 record, or "" when it has none.
    return state.read_text().strip() if state.is_file() else ""
