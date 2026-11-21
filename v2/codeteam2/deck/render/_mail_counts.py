"""Waiting mail less broadcasts, and the broadcasts, from one mail reading."""
from ._num import _num


def _mail_counts(cell, waiting_key="waiting", broadcasts_key="broadcasts"):
    waiting, broadcasts = _num(cell.get(waiting_key)), _num(cell.get(broadcasts_key))
    return (waiting - broadcasts if waiting is not None and broadcasts is not None else waiting), broadcasts
