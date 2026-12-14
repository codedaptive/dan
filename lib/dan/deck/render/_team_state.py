"""A team's state word: `halted`, its state, or `?`."""


def _team_state(t):
    return "halted" if t.get("state") == "HALTED" else t.get("state") or "?"
