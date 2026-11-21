import math


def round_robin(queued: list[dict], last_start: dict) -> list[dict]:
    """The queued jobs of one class in start order: each pick is the oldest job of the team whose last start in the
    class is least recent (a team with none is least recent; ties go to the team with the oldest submission), and
    counts as that team's newest start for the picks after it."""
    pending: dict = {}
    for job in sorted(queued, key=lambda j: j["submitted"]):
        pending.setdefault(job.get("team"), []).append(job)
    last = dict(last_start)
    virtual = max(last.values(), default=0)
    order = []
    while pending:
        team = min(pending, key=lambda t: (last.get(t, -math.inf), pending[t][0]["submitted"]))
        order.append(pending[team].pop(0))
        if not pending[team]:
            del pending[team]
        virtual += 1
        last[team] = virtual
    return order
