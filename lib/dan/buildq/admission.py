"""Team guarantees, class shares and the shared budget."""
from collections import Counter
from collections.abc import Callable, Iterable
from dan.paths.worktree import job_team


def class_pick(heads: dict[str, dict | None], running: list[dict], cfg) -> dict | None:
    """The shared pool's next job, or None: heads maps each class, in start order, to its next startable job (None
    when it has none), running is the queue's jobs (pool_totals keeps the shared pool's), cfg has `shares` and
    `budget`."""
    count, used = pool_totals(running)
    return next((head for cls, head in heads.items()
                 if head is not None and pool_admits(cls, heads, count, used, cfg)), None)


def pool_totals(jobs: Iterable[dict]) -> tuple[Counter, float]:
    """(count, used) of the shared pool: its running jobs outside the quick and long lanes per class, and the sum of
    their costs."""
    pool = [j for j in jobs if j.get("state") == "running" and j.get("guarantee") not in ("quick", "long")]
    return Counter(j.get("class") for j in pool), sum(j.get("cost") or 0 for j in pool)


def pool_admits(cls: str, heads: dict[str, dict | None], count: Counter, used: float, cfg) -> bool:
    """True when class cls's head (heads[cls], with a cost) may start: count is running jobs per class, used the sum
    of their costs, cfg has `shares` ({class: (guaranteed, ceiling)}) and `budget`."""
    guaranteed, ceiling = cfg.shares[cls]
    if count[cls] < guaranteed:
        return True
    reserved = sum(h["cost"] for o, h in heads.items() if o != cls and h and count[o] < cfg.shares[o][0])
    return used + heads[cls]["cost"] + reserved <= cfg.budget and (ceiling == 0 or count[cls] < ceiling)


FIELD = {"running": "running", "queued": "waiting"}  # job state -> the count it adds to


def team_counts(jobs: Iterable[dict]) -> dict:
    """{team: {"running": n, "waiting": n}} over the running and queued jobs."""
    counts: dict = {}
    for j in jobs:
        field = FIELD.get(j.get("state"))
        if field is None:
            continue
        team = job_team(j)
        name = team.removeprefix("team-") if team else "-"
        counts.setdefault(name, {"running": 0, "waiting": 0})[field] += 1
    return counts


def busy_teams(jobs: Iterable[dict]) -> set[str | None]:
    """Every team with a running job, in any lane, plus None."""
    return {job_team(j) for j in jobs if j.get("state") == "running"} | {None}


def team_slot(jobs: Iterable[dict], classes: Iterable[str],
              startable: Callable[[dict], bool]) -> dict | None:
    """The job the team guarantee starts next, or None when no team qualifies."""
    jobs = list(jobs)
    no_start = busy_teams(jobs)
    rank = {cls: n for n, cls in enumerate(classes)}
    waiting = [j for j in jobs if j.get("state") == "queued" and j.get("class") in rank
               and job_team(j) not in no_start and startable(j)]
    first: dict = {}
    for j in sorted(waiting, key=lambda j: (rank[j["class"]], j["submitted"])):
        first.setdefault(job_team(j), j)
    return min(first.values(), key=lambda j: j["submitted"], default=None)
