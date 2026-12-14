"""The `halted` box: one row per team that is not up."""
from dan.timefmt.duration import duration

from ._box import _box
from ._c import _c
from ._column import _column
from ._fit import _fit
from ._g import _g
from ._mail_counts import _mail_counts
from ._num import _num
from ._team_state import _team_state

# Halted and alert rows give a team name 10 cells, as the mock's team column.
NAME_CAP = 10


def _halted(teams, width):
    rows = []
    for t in teams:
        if t.get("state") == "up":
            continue
        beat = _num(t.get("heartbeat_age_s"))
        mail, broadcasts = _mail_counts(t, "mail_waiting", "broadcasts_waiting")
        row = (_c("■ ", "salmon") + _column(_c(t.get("name") or "?", "dim"), NAME_CAP + 1) + _c(_team_state(t), "salmon")
               + _c(f" · loop off {duration(beat) if beat is not None else 'never started'}", "faint"))
        rows.append(_fit([(row, 0), (_c(f" · ✉ {_g(mail)} waiting", "amber") if mail and mail > 0 else [], 0),
                          (_c(f" · ◎ {_g(broadcasts)}", "dim") if broadcasts and broadcasts > 0 else [], 0)], width - 4))
    return _box(_c("halted", "dim bold"), rows, width) if rows else []
