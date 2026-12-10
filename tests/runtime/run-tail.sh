#!/bin/bash
# codeteam's cases that need no team, run apart from tests/run.sh: runs each run-tail-*.sh part, exiting 1 if any
# fails.
# Each part is called, not sourced: cases_start reads only $0's text for case names, so a sourced part's cases would be
# invisible to CODETEAM_RIT_SELECTOR.
dir="$(cd "$(dirname "$0")" && pwd)"
rc=0
for part in run-tail-audit.sh run-tail-init.sh; do
    bash "$dir/$part" || rc=1
done
exit $rc
