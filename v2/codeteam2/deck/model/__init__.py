"""What the snapshot means: the flags on each session and subagent, and the alerts, derived from plain dicts.

No I/O and no clock: every function takes `now`, so a fixture snapshot gives the same answer in a test as live.
The names below are the ones app, collect and server read from the package; each lives in the file named after it.
"""
from .alert_log import AlertLog
from .alerts import BUILD_PARTS
from .derive import THRESHOLDS, derive
