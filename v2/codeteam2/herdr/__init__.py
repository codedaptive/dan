"""A thin client for herdr (https://herdr.dev), the runtime codeteam v2 runs sessions on.

Everything goes through herdr's CLI, which prints one JSON object per command. Commands are
scoped to one herdr session (default "codeteam"), so codeteam's panes never mix with a
herdr the user runs for himself.
"""
from .constants import HERDR_BIN  # noqa: F401
from .herdr_error import HerdrError  # noqa: F401
from .launchd_label import launchd_label  # noqa: F401
from .herdr import Herdr  # noqa: F401
