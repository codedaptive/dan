"""The `log · <team>` box: the team's last messages and its top senders and recipients."""
from ._box import _box
from ._c import _c
from ._clock import _clock
from ._dicts import _dicts
from ._g import _g
from ._header import ROLE
from ._listed import _listed
from ._pad import _pad
from ._tag import _tag

KIND = {"REQUEST": "amber", "ANSWER": "blue", "DONE": "green", "PUSHED": "green", "READY": "teal",
        "NOTE": "purple", "BUG": "salmon"}


def _message_body(x):
    text = _c(f" {x.get('text') or ''}", "dim")
    note = x.get("note")
    if not note:
        return text
    return _c(" ") + _c(note, "salmon" if note.startswith("forward to ") else "teal") + text


def _messages(t, width, flash):
    if t.get("state") == "v1":
        return []
    m = t.get("messages")
    title = _c("log · ", "dim") + _c(t.get("name") or "?", "bold")
    if not isinstance(m, dict):
        return _box(title, [_c("messages ?", "amber")], width)
    roles = {s.get("name"): ROLE.get(s.get("role"), "dim") for s in t.get("sessions") or []}
    rows = []
    for x in _dicts(m.get("last"))[:10]:
        sender, recipient, kind = x.get("sender") or "?", x.get("recipient") or "?", x.get("kind") or "?"
        row = (_c(_clock(x.get("ts"), True), "faint") + _c(" ") + _pad(_c(sender, roles.get(sender, "dim")), 11)
               + _c(" → ", "dim") + _pad(_c(recipient, roles.get(recipient, "dim")), 11) + _c(" ")
               + _pad(_c(kind, KIND.get(kind, "dim") + " bold"), 7) + _message_body(x))
        lit = flash and (t.get("name"), x.get("id")) in flash
        rows.append(_tag(_pad(row, width - 4), f"~flash:{t.get('name')}:{x.get('id')}" if lit else None))
    for label, key in (("from", "top_senders"), ("to", "top_recipients")):
        top = [_c(f"{name} {n}", "dim") for name, n in (m.get(key) or [])[:5]]
        rows.append(_c(f"{label} ", "dim") + (_listed(top, width - 4 - len(label) - 1, "  ") if top else _c("–", "dim")))
    right = (_c(f"↓{_g(m.get('delivered_today'))} ", "dim")
             + _c(f"held {_g(m.get('held'))}", "salmon" if m.get("held") else "dim")
             + _c(f" queued {_g(m.get('queued'))} bcast {_g(m.get('broadcasts_today'))}", "dim"))
    return _box(title, rows, width, right=right)
