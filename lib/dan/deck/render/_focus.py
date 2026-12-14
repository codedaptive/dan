"""The focus box for the cursor's session."""
from dan.timefmt.duration import duration

from ._bar import _bar
from ._box import _box
from ._c import _c
from ._clock import _clock
from ._ctx_colour import _ctx_colour
from ._dicts import _dicts
from ._ease import _ease
from ._fit import _fit
from ._g import _g
from ._header import ROLE
from ._mail import _mail
from ._more import _more
from ._num import _num
from ._prompt_dur import _prompt_dur
from ._pulse import _pulse
from ._state import _state
from ._tag import _tag
from ._turns import _turns
from ._usd import _usd
from ._wrap import _wrap


def _flags(s, now):
    f = s.get("flags") or {}
    parts = []
    if f.get("waiting_on_finished_child"):
        parts.append(_c("child done", "salmon bold"))
    if s.get("prompt_since") is not None or s.get("prompt_first_seen") is not None or f.get("permission_prompt"):
        parts.append(_c(f"permission prompt {_prompt_dur(s, f, now)}", "amber"))
    if f.get("blocked") or (s.get("herdr") or {}).get("status") == "blocked":
        parts.append(_c(f"blocked {duration(_num(f.get('blocked_for_s')))}", "salmon bold"))
    if s.get("draft_since") is not None or f.get("typing"):
        parts.append(_c("typing", "amber"))
    if s.get("api_error") or f.get("api_error"):
        parts.append(_c("api error", "amber"))
    if _num(s.get("idle_exit_in_s")) is not None:
        parts.append(_c(f"exit {duration(_num(s.get('idle_exit_in_s')))}", "faint"))
    return parts


def _model(s):
    model = str(s.get("model") or "?").removeprefix("claude-")
    if model.startswith("opus-"):
        return "Opus " + model[5:].replace("-", ".")
    if model.startswith("sonnet-"):
        return "Sonnet " + model[7:].replace("-", ".")
    return model[:12]


def _focus_context(s, gauge, motion):
    """gauge is the box's ease key stem, `focus:<team>/<key>:ctx`."""
    ctx = s.get("context") or {}
    pct, window = _num(ctx.get("used_pct")), _num(ctx.get("window"))
    tokens = "?" if pct is None or window is None else f"{window * pct / 100000:.0f}"
    win = "?" if window is None else f"{window / 1e6:.1f}"
    percent = _c(f" {_g(pct)}%", f"{_ctx_colour(pct)} bold")
    return (_c("ctx ", "dim") + _bar(pct, 100, 10, _ctx_colour(pct), _ease(motion, gauge))
            + (_tag(percent, _ease(motion, gauge + ":n")) if pct is not None else percent)
            + _c(f" {tokens}k/{win}M  ⟲{_g(ctx.get('compactions'))}{'+' if ctx.get('compactions_partial') else ''}", "dim"))


def _cache(s):
    cache = s.get("cache") or {}
    if cache.get("warm") is None:
        return _c("cache ?", "amber")
    if not cache.get("warm"):
        return _c("cache ◇ cold", "dim")
    hit = _num(cache.get("hit_ratio"))
    return (_c("cache ", "dim") + _c("◆ warm", "purple")
            + _c(f" {duration(_num(cache.get('expires_in_s')))} left · hit {'?' if hit is None else f'{hit * 100:.0f}'}%", "dim"))


def _tools(s, width):
    """`tools read → edit → bash`: the trace's names (else the recent tools'), oldest first; the oldest give way
    only as far as width needs, behind `… → `."""
    recent = s.get("recent") or {}
    trace = recent.get("trace")
    names = [str(n).lower() for n in trace] if isinstance(trace, list) else [
        str(t.get("name") or "?").lower() for t in _dicts(recent.get("tools"))]
    if not names:
        return _c("tools –", "dim")
    lead = "tools "
    while len(names) > 1 and len(lead) + len(" → ".join(names)) > width:
        lead, names = "tools … → ", names[1:]
    return _c(lead, "dim") + _c(" → ".join(names))


def _detail(s):
    recent = s.get("recent") or {}
    rows = [_c(f"tool {t.get('name') or '?'} {t.get('summary') or ''}", "dim") for t in _dicts(recent.get("tools"))[:5]]
    for m in _dicts(recent.get("messages"))[:5]:
        rows.append(_c(f"msg {'←' if m.get('dir') == 'in' else '→'} {_clock(m.get('ts'))} {m.get('peer') or '?'} "
                       f"{m.get('kind') or '?'} {m.get('text') or ''}", "dim"))
    return rows or [_c("nothing recent", "dim")]


def _focus(s, t, now, width, expanded, room, motion):
    """The cursor's session in one box of at most room rows, or [] when its facts alone do not fit; the
    expanded detail gives way first, its last kept line counting the rest."""
    glyph, word, colour, age = _state(s, now)
    gauge = f"focus:{t.get('name')}/{s.get('key')}:ctx"
    effort = s.get("effort") or "?"
    level = {"low": 1, "medium": 2, "high": 3, "xhigh": 4, "max": 5}.get(effort, 0)
    cost = s.get("cost") or {}
    flags = _flags(s, now)
    rows = [_fit([(_c("effort ", "dim") + _c("▮" * level, "coral") + _c("▯" * (5 - level), "faint")
                   + _c(f" {effort}", "coral bold") + _c("   role ", "dim")
                   + _c(s.get("role") or "?", ROLE.get(s.get("role"), "dim")), 0),
                  (_c(f" · {t.get('name') or '?'}", "dim"), 1)], width - 4),
            _focus_context(s, gauge, motion),
            _c(_usd(cost.get("session_usd")), "bold") + _c(" session   ", "dim")
            + _c(_usd(cost.get("seat_today_usd")) + ("+" if cost.get("seat_today_partial") else ""), "bold")
            + _c(" seat today", "dim"), _cache(s), _tools(s, width - 4), _turns(s, width - 4)]
    rows += _mail(s, width - 4)
    rows += _wrap(_c("flags ", "dim"), flags or [_c("none", "dim")], width - 4)
    spare = room - len(rows) - 2
    if spare < 0:
        return []
    detail = _more(_detail(s), spare) if expanded else []
    return _box(_c(f"{_model(s)} · {s.get('name') or s.get('key') or '?'}", "coral bold"), rows + detail, width,
                "coral", _tag(_c(f"{glyph} {word}", colour), _pulse(word, motion)) + _c(f" {age}", "dim"))
