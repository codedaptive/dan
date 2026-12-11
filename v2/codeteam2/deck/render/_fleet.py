"""FLEET: one cell per team, up teams first, with free space and late loops in the caption."""
from ._box import _box
from ._c import _c
from ._column import _column
from ._ease import _ease
from ._fit import _fit
from ._free import _free
from ._g import _g
from ._lanes import _lanes
from ._mail_counts import _mail_counts
from ._num import _num
from ._team_state import _team_state

# Display thresholds match model's defaults; threshold overrides affect alerts, not these gauges.
HEARTBEAT_RED_S = 60


def _fleet_mail(t, width):
    mail, broadcasts = _mail_counts(t, "mail_waiting", "broadcasts_waiting")
    up = t.get("state") == "up"
    waiting = _c(f"✉{_g(mail)}", "amber" if mail is None or mail > 0 else "faint") if up or mail else []
    ring = _c(f"{' ' if waiting else ''}◎{_g(broadcasts)}", "dim") if broadcasts and broadcasts > 0 else []
    if not up:
        return _fit([(waiting, 0), (ring, 0)], width) if waiting or ring else _c("loop off", "faint")
    return _fit([(waiting, 0), (ring, 0), (_c(f" {_g(t.get('msgs_last_hour'))}/h", "dim"), 0)], width)


def _fleet(teams, snap, width, motion):
    order = sorted(teams, key=lambda t: (t.get("state") != "up", -(_num(t.get("running")) or 0)
                                        if t.get("state") == "up" else 0))
    inner = max(1, width - 4)
    cell_width = max(14, inner // max(1, len(order)))
    per_row = max(1, inner // cell_width)
    cells = []
    for t in order:
        up = t.get("state") == "up"
        name = _c("● " if up else "■ ", "green" if up else "salmon") + _c(t.get("name") or "?", "bold" if up else "dim")
        lanes = _lanes(t, 6, _ease(motion, f"lanes:{t.get('name')}:fleet")) if up else _c(_team_state(t), "salmon")
        cells.append([_column(row, min(cell_width, inner))
                      for row in (name, lanes, _fleet_mail(t, min(cell_width, inner) - 1))])
    rows = []
    for start in range(0, len(cells), per_row):
        rows += [sum((cell[i] for cell in cells[start:start + per_row]), []) for i in range(3)]
    late = [str(t.get("name") or "?") for t in teams if t.get("state") == "up"
            and (_num(t.get("heartbeat_age_s")) or 0) > HEARTBEAT_RED_S]
    right = _free(snap) + _c(" · loops ", "dim") + _c(", ".join(late) if late else "all beating", "salmon" if late else "green")
    return _box(_c("FLEET", "bold") + _c(f" · {len(teams)} team{'s' if len(teams) != 1 else ''}", "dim"), rows, width, right=right)
