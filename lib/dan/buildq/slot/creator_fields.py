from dan.buildq.creator_reason import REASON
from dan.model.exit_fields import exit_fields


def creator_fields(rc: int) -> dict:
    return {"reason": REASON, **exit_fields(rc, REASON)}
