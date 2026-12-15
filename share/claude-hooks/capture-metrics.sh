#!/bin/bash
set -uo pipefail
printf '%s' "$(cat)" | /opt/homebrew/bin/python3 -ES -X lazy_imports=all "${BASH_SOURCE[0]%/*}/../../bin/hook-capture-metrics.py" 2>/dev/null || echo ""
exit 0
