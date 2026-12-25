"""_is_rule: whether a plain line is one of the horizontal rules around the input box (draft, _agent_rows)."""


def _is_rule(text):
    t = text.strip()
    return len(t) >= 10 and t[:3] == "───"
