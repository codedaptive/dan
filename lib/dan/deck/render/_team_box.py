"""One team's box: lanes, mail and cost, the 24h sparkline, the landing queue when the team has one, then a row
per session."""
from dan.timefmt.duration import duration

from ._bar import _bar
from ._box import _box
from ._c import _c
from ._column import _column
from ._ctx_colour import _ctx_colour
from ._dicts import _dicts
from ._ease import _ease
from ._fit import _fit
from ._fleet import HEARTBEAT_RED_S
from ._g import _g
from ._header import ROLE
from ._landing_line import _landing_line
from ._lanes import _lanes
from ._len import _len
from ._mail_age import _mail_age
from ._mail_counts import _mail_counts
from ._mapping import _mapping
from ._num import _num
from ._pad import _pad
from ._prompt_dur import _prompt_dur
from ._pulse import _pulse
from ._state import _state
from ._tag import _tag
from ._team_state import _team_state
from ._usd import _usd
from .sparkline import sparkline

# A session row's cells other than its name and badge: cursor 1, glyph 2, age 8, context bar 8 (6 cells between
# two edges), percent 4, cost 8.
SESSION_FIXED = 31
# The name column is the spec's 20-wide name plus a gap; it gives way to badges down to a 12-cell name,
# which leaves room for 11 characters before the `…`.
NAME_COLUMN, NAME_FLOOR = 21, 12


def _waiting_badge(mail):
    waiting, broadcasts = _mail_counts(mail)
    if waiting and waiting > 0:
        return _c(f" ✉{_g(waiting)} {duration(_num(_mail_age(mail)))}", "amber")
    if broadcasts and broadcasts > 0:
        return _c(f" ◎{_g(broadcasts)}", "dim")
    return []


def _badge(s, now):
    """The first badge that applies, with its leading gap; ` child done ` is drawn as a chip. A permission prompt is
    the short ` prompt <dur>` (at most 14 cells for any wait under 100 days, e.g. ` prompt 23h59m`), so it shows
    whole at every width test_deck_fit.py checks (80 to 240 columns). It comes before blocked, since herdr shows a
    permission dialog as blocked."""
    f, m = s.get("flags") or {}, s.get("mail") or {}
    if f.get("waiting_on_finished_child"):
        return _c(" child done ", "salmon bold")
    if s.get("prompt_since") is not None or s.get("prompt_first_seen") is not None or f.get("permission_prompt"):
        return _c(f" prompt {_prompt_dur(s, f, now)}", "amber")
    if f.get("blocked") or (s.get("herdr") or {}).get("status") == "blocked":
        return _c(" blocked", "salmon bold")
    if f.get("held") or m.get("held"):
        return _c(f" held {_g(m.get('held'))}", "salmon")
    if s.get("draft_since") is not None or f.get("typing"):
        return _c(" typing", "amber")
    if s.get("api_error") or f.get("api_error"):
        return _c(" api error", "amber")
    badge = _waiting_badge(m)
    if badge:
        return badge
    if _num(s.get("idle_exit_in_s")) is not None:
        return _c(f" exit {duration(_num(s.get('idle_exit_in_s')))}", "faint")
    return []


def _flash_ids(t, flash):
    """{match: newest id} over the team's logged messages that are in flash. A message with a `target` (the session
    key its recipient resolved to; the recipient itself can be `all` or a comma list) matches ("key", target); one
    without matches ("any", recipient), a session's name or key. A target naming no session matches no row."""
    ids = {}
    for x in _dicts(_mapping(t.get("messages")).get("last")) if flash else ():
        match, mid = ("key", x["target"]) if "target" in x else ("any", x.get("recipient")), x.get("id")
        if match[1] and (t.get("name"), mid) in flash:
            ids[match] = max(ids.get(match, mid), mid)
    return ids


def _session_row(s, now, current, name_width, badge, gauge, motion):
    """gauge is the row's ease key stem, `row:<team>/<key>:ctx`."""
    glyph, word, colour, age = _state(s, now)
    pct = _num((s.get("context") or {}).get("used_pct"))
    name = _c(s.get("name") or s.get("key") or "?", ROLE.get(s.get("role"), "dim") + (" bold" if current else ""))
    percent = _c(f"{_g(pct):>3}%", _ctx_colour(pct))
    return (_c("▸" if current else " ", "coral bold") + _tag(_c(glyph + " ", colour), _pulse(word, motion))
            + _column(name, name_width) + _c(f"{age:>6}  ", "dim")
            + _bar(pct, 100, 6, _ctx_colour(pct), _ease(motion, gauge))
            + (_tag(percent, _ease(motion, gauge + ":n")) if pct is not None else percent)
            + _c(f"{_usd((s.get('cost') or {}).get('session_usd')):>8}") + badge)


def _team_box(t, now, current, width, motion, flash):
    ss, messages = t.get("sessions") or [], t.get("messages")
    name = t.get("name") or "?"
    costs = [_num((s.get("cost") or {}).get("session_usd")) for s in ss]
    known = [cost for cost in costs if cost is not None]
    mail, broadcasts = _mail_counts(t, "mail_waiting", "broadcasts_waiting")
    rows = [_fit([(_lanes(t, 10, _ease(motion, f"lanes:{name}:box")) + _c(" lanes  ·  ", "dim"), 0),
                  (_c(f"✉ {_g(mail)}", "amber" if mail else "dim"), 0),
                  (_c(f"  ·  ◎ {_g(broadcasts)}", "dim") if broadcasts and broadcasts > 0 else [], 0),
                  (_c("  ·  ", "faint") + _c(f"{_usd(sum(known) if known else None)} today", "coral"), 0)], width - 4)]
    if isinstance(messages, dict):
        spark = sparkline(messages.get("hourly") or [])
        rows.append(_c("24h ", "dim") + [(glyph, "faint" if glyph == "·" else "blue") for glyph in spark]
                    + _c(f"  {_g(messages.get('last_hour'))}/h", "bold"))
    else:
        rows.append(_c("24h ?", "amber"))
    if isinstance(t.get("landing"), dict):
        rows.append(_landing_line(t["landing"], width - 4))
    badges = [_badge(s, now) for s in ss]
    # One name column per box keeps the ages aligned; it narrows so the widest badge shows whole.
    widest = max(map(_len, badges), default=0)
    name_width = max(NAME_FLOOR + 1, min(NAME_COLUMN, width - 4 - SESSION_FIXED - widest))
    flashed = _flash_ids(t, flash)
    for s, badge in zip(ss, badges):
        row = _session_row(s, now, s is current, name_width, badge, f"row:{name}/{s.get('key')}:ctx", motion)
        matches = (("key", s.get("key")), ("any", s.get("name")), ("any", s.get("key")))
        ids = [flashed[m] for m in matches if m in flashed]
        # Padded here whether it flashes or not: the flash then covers the row's closing `…`, and motion on and
        # off keep the same segments.
        rows.append(_tag(_pad(row, width - 4), f"~flash:{name}:{max(ids)}" if ids else None))
    beat = _num(t.get("heartbeat_age_s"))
    right = (_c("● up", "green") + _c(" · loop ", "dim")
             + _c(duration(beat), "amber" if beat is None else "salmon" if beat > HEARTBEAT_RED_S else "dim")) if t.get("state") == "up" else _c(_team_state(t), "salmon")
    title = _c(name, "bold") + _c(f" · {len(ss)} session{'s' if len(ss) != 1 else ''}", "dim")
    return _box(title, rows, width, "blue" if any(s is current for s in ss) else "edge", right)
