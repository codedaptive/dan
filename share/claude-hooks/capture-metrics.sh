#!/bin/bash
set -uo pipefail
printf '%s' "$(cat)" | /opt/homebrew/bin/python3 -IS -X lazy_imports=all -c '
import os, sys
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(sys.argv[1])), "../../lib")))
from dan.adapters.files import LocalFiles
from dan.adapters.clock import SystemClock
from dan.hooks.metrics import capture
folder = os.path.expanduser(os.environ.get("CLAUDE_METRICS_DIR", "~/devlop/ddfactory/control/gauntlet/statusline"))
print(capture(sys.stdin, LocalFiles(), SystemClock(), folder, os.getcwd()))
' "$0" 2>/dev/null || echo ""
exit 0
