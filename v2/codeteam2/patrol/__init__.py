"""codeteam v1's patrol, run by the v2 loop: what the orchestrator would otherwise learn only by asking.

Most checks are v1's (its lane ledgers through `lane_work`, its branch rule through `branch_leftovers`), plus the
landing tool's open work-order records, read once a round, whose trees with a lead at work count as a lane's
running leads, and the land checks read codeteam-land's records; STALLED WAIT (patrol_stalled_waits), ABSENT
WITH MAIL (lane_lines, from the loop's store) and NOT TAKEN UP (unanswered_requests, from the store's recent rows of the lane
and the orchestrator, and the commits on the team's base and landing branches) are v2's own. A session's state comes
from herdr, not v1's guesses. Findings are recorded in team/v2/patrol.json, shown by `codeteam2 status` and the board;
the new ones ride along with the orchestrator's next prompt, and only those whose kind is in WAKES wake it (spend
analysis, 2026-10-25: Opus request leads waited 276 h in total; report stalls without waking the orchestrator each
time). A team with `[v2] status_lists` on adds its task lists' "LISTS: " exception lines (codeteam2.lists), which
only ride along (once when first seen, again only after one clears and returns), whatever their text holds.

One function per file here. The checks findings and stalled_work_orders call are names on this package, which
they read at call time, so tests patch them here (findings.py names the tests).
"""
from ..lane_lines import READY, lane_lines  # noqa: F401
from ..own_since import own_since  # noqa: F401
from ..own_work_time import own_work_time  # noqa: F401
from ..patrol_landing import patrol_landing  # noqa: F401
from ..patrol_squash_held import patrol_squash_held  # noqa: F401
from ..patrol_stalled_waits import patrol_stalled_waits  # noqa: F401
from ..queue_refusals import queue_refusals  # noqa: F401
from ..retired_work_orders import retired_work_orders  # noqa: F401
from ..staged_trees import staged_trees  # noqa: F401
from ..team_idle import team_idle  # noqa: F401
from ..work_order_records import work_order_records  # noqa: F401
from .constants import TEXT, WAKES  # noqa: F401
from .disk_warning import DISK_REARM_GIB, DISK_REARM_S, DISK_WARN_GIB, disk_warning  # noqa: F401
from .landing_work_orders import landing_work_orders  # noqa: F401
from .latest import latest  # noqa: F401
from .record import record  # noqa: F401
from .running_lands import running_lands  # noqa: F401
from .stalled_work_orders import STALL_MIN, stalled_work_orders  # noqa: F401
from .unanswered_requests import unanswered_requests  # noqa: F401
from .waiting_reviews import REVIEW_WAIT_H, waiting_reviews  # noqa: F401
from .findings import findings  # noqa: F401
