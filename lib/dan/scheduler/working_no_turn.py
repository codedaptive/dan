"""Alerts for sessions herdr shows working whose delivered prompt never started a turn."""
from .constants import COMPACT_GRACE_S
from .last_mids import last_mids


def working_no_turn(kinds, status, st, now, alert_min, leaving):
    """("alert", key, minutes, "working") per working session whose delivered prompt has waited alert_min for a turn."""
    acts = []
    for k in kinds:
        rec = st.get(k, {})
        if status.get(k) != "working" or k in leaving or rec.get("alerted") \
                or not rec.get("awaiting_turn") or not last_mids(rec):
            continue
        waited = now - (rec.get("delivered_at") or now)
        if waited >= max(alert_min * 60, COMPACT_GRACE_S if rec.get("compacting") else 0):
            mins = waited / 60
            acts.append(("alert", k, round(mins, 1), "working"))
    return acts
