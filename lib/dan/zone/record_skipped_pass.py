from dan.zone.constants import PASSING
from dan.zone.record_skipped import record_skipped


def record_skipped_pass(rec: dict) -> bool:
    return rec.get("result") in PASSING and record_skipped(rec) > 0
