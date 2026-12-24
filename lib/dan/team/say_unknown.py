from dan.team.tool_senders import TOOL_SENDERS


def unknown_names(team, names, sender, channel, is_other_team):
    """The names in `names` that would reach no one, in order. `sender` is the sending session (None: not a session,
    whose fallback is never itself); `is_other_team(name)` is true when `say` forwards that name to another team."""
    if sender is None:
        return []
    out = []
    for n in names:
        if n.strip().lower() in (*TOOL_SENDERS, "creator") or team.is_user(n) or is_other_team(n):
            continue
        if team.session(n) is None and team.resolve_recipient(n, channel).key == sender.key:
            out.append(n)
    return out
