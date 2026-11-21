"""A thin client for herdr (https://herdr.dev), the runtime codeteam v2 runs sessions on.

Everything goes through herdr's CLI, which prints one JSON object per command. Commands are
scoped to one herdr session (default "codeteam"), so codeteam's panes never mix with a
herdr the user runs for himself.
"""
# Tests patch through the package: herdr.time and herdr.subprocess (test_v2.py, test_herdr.py), herdr.os and
# herdr.Path (test_herdr.py). Each is the shared module or class, so the patch reaches every file of this package.
import os  # noqa: F401
import subprocess  # noqa: F401
import time  # noqa: F401
from pathlib import Path  # noqa: F401

from .constants import HERDR_BIN  # noqa: F401
from .herdr_ensure_server import LAUNCHD_DIR  # noqa: F401
from .herdr_error import HerdrError  # noqa: F401
from .launchd_label import launchd_label  # noqa: F401
from .herdr import Herdr  # noqa: F401
