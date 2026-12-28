"""Runtime.ensure_loop: start the team's loop in its own terminal when it is not alive."""
from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.tab import Tab
from dan.manifest.tab_label import tab_label
from dan.model.team_session import team_session
from dan.seat.seat_labels import seat_labels
from dan.team.constants import CODETEAM2

if TYPE_CHECKING:
    from dan.model.terminal import Terminal


def ensure_loop(self) -> Terminal | None:
    """The new loop's terminal, or None when the loop is alive."""
    if self.terminals is None:
        raise SystemExit(f"the loop is not started: hc session {team_session(self.team.product)} has no terminals")
    if self.loop_alive():
        return None
    labels = seat_labels(self.team.product, "loop")
    for terminal in self.terminals.list(labels=labels, finished=True):
        if terminal.state == "live":
            self.terminals.kill(terminal.address)
        self.terminals.rm(terminal.address)
    return self.terminals.run("loop", str(self.team.data.root), [str(CODETEAM2), "run", str(self.team.manifest)],
                              labels=labels | {"herdr.tab": tab_label(self.team.product, Tab.TEAM)})
