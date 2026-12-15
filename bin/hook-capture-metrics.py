import os
import sys

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.hooks.metrics import capture

folder = os.path.expanduser(os.environ.get("CLAUDE_METRICS_DIR", "~/devlop/ddfactory/control/gauntlet/statusline"))
print(capture(sys.stdin, LocalFiles(), SystemClock(), folder, os.getcwd()))
