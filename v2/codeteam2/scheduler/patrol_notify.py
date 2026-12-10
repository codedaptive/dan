"""Tell Bob, through herdr, of the new patrol findings he must hear of himself: a dead lead, a team idle with open
work."""
from ..lists.lists_prefix import LISTS


def patrol_notify(self, new: list[str]) -> None:
    """One herdr notification for the dead leads among `new`, then one for a team idle with open work; each body is
    cut to 300 characters. A task-list exception line (LISTS) only rides along: its subject is free text and may
    hold "DEAD LEAD" by chance, so it never notifies. `self` is the Runtime; its herdr is reached only when there is
    something to send."""
    dead = [x for x in new if not x.startswith(LISTS) and "DEAD LEAD" in x]
    if dead:
        self.herdr.notify(f"codeteam {self.team.product}: a request lead died", "; ".join(dead)[:300])
    # The orchestrator may be the stuck session, so Bob hears of a whole team stopped too (Q-stall-alarm (a), D516).
    idle = [x for x in new if x.startswith("TEAM IDLE WITH WORK")]
    if idle:
        self.herdr.notify(f"codeteam {self.team.product}: the team is idle with open work", idle[0][:300])
