"""codeteam2: codeteam's runtime on herdr.

    codeteam2 up <manifest>                 the team's herdr workspace, roles, the staff (one start at a time), the loop
    codeteam2 run <manifest> [--once]       the loop (normally in the workspace's daemon pane)
    codeteam2 say [--no-wake] <manifest> <channel> <sender> <TYPE> <to> <text...>
                                            send a message (v1's signature, so role files keep working);
                                            in a session (CODETEAM_SESSION) <sender> must be that
                                            session, or codeteam (tools); else an unknown CODETEAM_SESSION is refused;
                                            --no-wake starts no one: a sleeping session holds it until it runs
                                            (passed on to another team's say, link:<team> and a link to another
                                            team's assistant included; refused for this team's external assistants'
                                            channels and an assistant's own links)
    codeteam2 watch <manifest> <name> [--now]   messages for a session that are not delivered yet
    codeteam2 await <manifest> <lane> <feature>   record that the lane waits for a feature (v1's wait record);
                                            push-up of that feature sends the lane a NOTE
    codeteam2 launch <manifest> <name...>   start sessions now, one at a time (the loop also starts them for mail)
    codeteam2 sleep <manifest> <name>       end a session (/exit) when it is idle; one with background work is left running unless --force
                                            (one the loop restarted in the last 5 minutes is refused, even with --force)
    codeteam2 restart-when-safe <manifest> <name...|all>   mark sessions for a fresh restart: the loop ends each once it is idle
                                            with no queued mail and no background work (all skips designers)
    codeteam2 status <manifest>             every session's real state and its mail
    codeteam2 lists <manifest> [--milestones]   the task lists' exception lines; --milestones adds the milestone summary
    codeteam2 tail <manifest>               follow the team's messages live
    codeteam2 compact-now <manifest> <name> [transcript]   /compact, then the resume line, when idle
    codeteam2 drop <manifest> <id...> [--note TEXT]   take messages out of the queue (kept on record): queued,
                                            held, or prompted and still awaiting their turn; says per id,
                                            exits 1 when any id was not dropped
    codeteam2 ensure-loop <manifest>        start herdr's server and the loop if the team is up and they are not
                                            (run every minute by v1's cron wake for a team on v2)
    codeteam2 down <manifest> [--close]     end every session; --close removes the workspace, except when a session's owner is unknown (kept)

Everything else (unit, squash, push-up, integrate, promote, sweep, ...) is codeteam v1's.
"""
# `python3 -m codeteam2.cli` loads this package before __main__ runs.
import sys
from pathlib import Path

_lib = str(Path(__file__).resolve().parents[3] / "lib")
if _lib not in sys.path:
    sys.path.insert(0, _lib)

from codeteam2.program import open_runtime as Runtime  # noqa: F401
from codeteam2.program import open_team as Team  # noqa: F401
from .cmd_await import cmd_await  # noqa: F401
from .cmd_compact_now import cmd_compact_now  # noqa: F401
from .cmd_down import cmd_down  # noqa: F401
from .cmd_drop import cmd_drop  # noqa: F401
from .cmd_ensure_loop import cmd_ensure_loop  # noqa: F401
from .cmd_halt import cmd_halt  # noqa: F401
from .cmd_launch import cmd_launch  # noqa: F401
from .cmd_lists import cmd_lists  # noqa: F401
from .cmd_restart_when_safe import cmd_restart_when_safe  # noqa: F401
from .cmd_run import cmd_run  # noqa: F401
from .cmd_say import TYPES, cmd_say  # noqa: F401
from .cmd_sleep import cmd_sleep  # noqa: F401
from .cmd_status import cmd_status  # noqa: F401
from .cmd_tail import cmd_tail  # noqa: F401
from .cmd_unhalt import cmd_unhalt  # noqa: F401
from .cmd_up import cmd_up  # noqa: F401
from .cmd_watch import cmd_watch  # noqa: F401
from .for_creator import for_creator  # noqa: F401
from .forward import forward  # noqa: F401
from .logger import LOG_MAX, logger  # noqa: F401
from .other_team import other_team  # noqa: F401
from .main import main  # noqa: F401
