from .processes import Processes
from .rt_mail import RtMail
from .rt_registry import RtRegistry
from .rt_sweep import RtSweep


class Supervisor(Processes, RtRegistry, RtMail, RtSweep):
    """Registry and process commands shared by the session and codeteam-rt."""

    HOUR = 3600
    IDLE_CHECK = "_idle-check-"

    def __init__(self, ports):
        super().__init__(ports)
        self.EXIT_AFTER = float(ports.env.get("CT_EXIT_HOURS", "1")) * self.HOUR
        self.COMPACT_AFTER = float(ports.env.get("CT_COMPACT_HOURS", "3")) * self.HOUR
        self.EXIT_WAIT = float(ports.env.get("CT_EXIT_WAIT", "15"))
        self.KILL_WAIT = float(ports.env.get("CT_KILL_WAIT", "15"))
