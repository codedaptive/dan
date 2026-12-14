"""The header line with the fleet's counts, and the legend under it."""
from ._c import _c
from ._centre import _centre
from ._clock import _clock
from ._fit import _fit
from ._listed import _listed
from ._num import _num

ROLE = {"orc": "coral", "designer": "purple", "guard": "teal", "lane": "blue"}


def _header(snap, teams, alerts, width, team_filter):
    up = sum(t.get("state") == "up" for t in teams)
    lanes = sum(_num(t.get("lanes_running")) or 0 for t in teams)
    dot = _c(" · ", "dim")
    # The counts, the filter and the source errors are what the reader acts on; the clock gives way, and
    # LANES WORKING before it, since the fleet box shows every team's lanes.
    fields = [(_c("CODETEAM DECK", "bold"), 0), (dot + _c(f"{up} UP", "green bold"), 0),
              (dot + _c(f"{len(teams) - up} HALTED", "salmon bold"), 0),
              (dot + _c(f"{lanes:g} LANES", "blue bold") + _c(" WORKING", "bold"), 2),
              (dot + _c(f"▲ {len(alerts)} ALERTS", "amber bold"), 0), (_c(f" · {_clock(snap.get('at'))}", "dim"), 1)]
    if team_filter:
        fields.append((_c(f" · team {team_filter}", "blue"), 0))
    if snap.get("errors"):
        fields.append((_c(f" · {len(snap['errors'])} source errors", "salmon"), 0))
    legend = [_c(f"■ {role}", ROLE.get(role, "dim")) for role in ("orc", "designer", "guard", "lane", "crew")]
    legend += [_c(f"{glyph} {word}", colour) for glyph, word, colour in (
        ("●", "working", "green"), ("◐", "between turns", "sky"), ("○", "idle", "dim"), ("✓", "done", "green"),
        ("■", "blocked", "salmon"))]
    return [_centre(_fit(fields, width), width), _centre(_listed(legend, width), width), _c(" " * width)]
