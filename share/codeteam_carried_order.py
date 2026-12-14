"""One open work order as the carried-commits check weighs it (Orc-Codegraph #4653, D559)."""
from datetime import datetime, timezone
from dan.model.records import Order

from codeteam_unlanded_commits import unlanded_commits

_CUT_FIRST = datetime.min.replace(tzinfo=timezone.utc)


def carried_order(rec: dict, landing: str) -> Order:
    """The order for a work order record. wo-retire's stand-in record for a tree wo-cut never recorded has no cut
    time, and counts as cut first."""
    cut = datetime.fromisoformat(rec["cut"]) if "cut" in rec else _CUT_FIRST
    return Order(rec["wo"], unlanded_commits(rec.get("tree"), landing), cut)
