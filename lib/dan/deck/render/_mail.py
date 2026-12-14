"""The focus box's mail rows."""
from dan.timefmt.duration import duration

from ._c import _c
from ._g import _g
from ._mail_age import _mail_age
from ._mail_counts import _mail_counts
from ._num import _num
from ._wrap import _wrap


def _mail(s, width):
    mail = s.get("mail") or {}
    waiting, broadcasts = _mail_counts(mail)
    oldest = _mail_age(mail)
    parts = [_c(f"✉ {_g(waiting)}", "amber" if waiting else "dim") + _c(" waiting", "dim")]
    if broadcasts is not None:
        parts.append(_c(f"◎ {_g(broadcasts)} broadcasts", "dim"))
    parts += [_c(f"↓{_g(mail.get('delivered_today'))} today", "dim"),
              _c(f"oldest {duration(_num(oldest)) if oldest is not None else '–'}", "dim")]
    if mail.get("held"):
        parts.append(_c(f"held {_g(mail.get('held'))}", "salmon bold"))
    return _wrap(_c("mail ", "dim"), parts, width, " · ")
