"""settle_startup_mail: the mail of a seat's first prompt, taken once a model answers it, else put back."""
from dan.model.scheduler import START_GRACE_S

from .answered_since import answered_since


def settle_startup_mail(rt, key: str, rec: dict, status: str, turn_before: int | None, now: float) -> None:
    """One look at rec["startup_mids"]; turn_before counts the turns the run had ended as of the previous tick. An
    answer since the start takes the mail, even from a seat that has exited. With none, the mail goes back once the
    seat is absent START_GRACE_S after the start, or turn_before is at least 1: the transcript has had a tick to show
    that turn's answer. Until then it stays in the first prompt."""
    if not rec.get("startup_mids"):
        return
    started = rec.get("starting_at") or 0
    if answered_since(rt.files, rt.transcript(rec), started):
        rec["startup_mids"] = []
    elif status == "absent" and now - started >= START_GRACE_S:
        rt._put_back_startup_mail(key, rec, "did not come up")
    elif turn_before:
        rt._put_back_startup_mail(key, rec, "its first turn ran no model answer")
