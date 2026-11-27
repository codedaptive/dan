"""hold_stamp: a hold's or a review request's time as queue shows it."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def hold_stamp(iso: str) -> str:
    """iso as "%m-%d %H:%M"."""
    # The record's own UTC offset, as written: no conversion to this machine's zone.
    return host.dt.datetime.fromisoformat(iso).strftime("%m-%d %H:%M")
