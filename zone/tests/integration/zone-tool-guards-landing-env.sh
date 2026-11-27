#!/bin/bash
# The landing gate's environment must not reach the guards under test: zone/tests/integration/zone-tool-guards.sh, run with
# CODETEAM_LANDING=1 ZONE_CHECK=0, must still exit 0 and print no '  FAIL ' line.
set -u
root="$(cd "$(dirname "$0")/../../.." && pwd)"
output="$(CODETEAM_LANDING=1 ZONE_CHECK=0 bash "$root/zone/tests/integration/zone-tool-guards.sh" 2>&1)"; rc=$?
if [ "$rc" -eq 0 ] && ! grep -q '^  FAIL ' <<<"$output"; then
  echo "ok   guards script exits 0 with no FAIL lines under landing environment"; exit 0
fi
printf '%s\n' "$output"
echo "FAIL guards script under landing environment: exit $rc, or FAIL lines above"
exit 1
