"""Runtime.loop_alive: whether the team's loop has a live terminal and a fresh heartbeat."""
from dan.seat.seat_labels import seat_labels

from .constants import HEARTBEAT_FLOOR_S


def loop_alive(self) -> bool:
    if self.terminals is None:
        return False
    if not any(t.state == "live" for t in self.terminals.list(labels=seat_labels(self.team.product, "loop"))):
        return False
    try:
        beat = int(self.files.read_text(self.team.dir / "heartbeat"))
    except (OSError, ValueError):
        return False
    return self.clock.now() - beat < max(3 * self.team.poll_s, HEARTBEAT_FLOOR_S)
