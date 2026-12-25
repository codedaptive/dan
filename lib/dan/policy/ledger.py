"""How the session ledger splits the same rows under different coordinators."""
import re
from collections.abc import Iterable, Iterator

from dan.model.patrol import WAIT_STAGE, LaneStates

# An absent helper record cannot prove that the lead ended.
_ALIVE = {"retry wait", "blocked", "quiet", "not found"}


def parse_rows(text: str) -> list[list[str]]:
    parts = ([x.strip() for x in line.split("·")] for line in text.splitlines() if not line.startswith("kept:"))
    return [row for row in parts if len(row) == 3]


def tree_tokens(field: str) -> list[str]:
    """Preserve the exact tree spellings used for worktree lookup."""
    return [token for token in field.split(",") if token and token != "-"]


def lead_ids(tokens: Iterable[str]) -> Iterator[str]:
    for raw in tokens:
        token = raw.strip()
        if token.startswith("agent-") and "/" not in token:
            yield token.removeprefix("agent-")


def queued_or_awaited(stage: str, waits: set[str]) -> bool:
    return stage == "queued" or bool(waits.intersection(re.findall(r"[A-Za-z0-9._-]+", stage)))


def stage_waits(stage: str, waits: set[str]) -> bool:
    return queued_or_awaited(stage, waits) or bool(WAIT_STAGE.match(stage))


def has_live_lead(leads):
    return any(lead[1] in _ALIVE for lead in leads)


def split_rows(rows, evidence, now, *, iso_epoch) -> LaneStates:
    """Evidence arrives in ledger order for rows that are neither waiting, held nor queued.
    Handed-back leads remain in states but contribute to none of the three counts.
    """
    active, dead, parked, states = [], [], 0, {}
    for name, leads, tree, order_age_min in evidence:
        states[name] = leads
        if has_live_lead(leads):
            active.append(name)
        elif any(lead[1] == "dead" for lead in leads):
            if tree or now - max(iso_epoch(lead[3], expand_z=True) for lead in leads if lead[1] == "dead") < 86400:
                dead.append(name)
            else:
                parked += 1
        elif not leads:
            if tree or (order_age_min is not None and order_age_min < 24 * 60):
                active.append(name)
            else:
                parked += 1
    queued = [name for name, stage, _ in rows if stage == "queued"]
    return LaneStates(rows, active, dead, parked, queued, states)
