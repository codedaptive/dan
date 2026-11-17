#!/bin/bash
# The landing gate's environment must not reach the guards under test;
# the guards script must still pass when invoked from that environment.
set -u

root="$(cd "$(dirname "$0")/../../.." && pwd)"
output="$(CODETEAM_LANDING=1 ZONE_CHECK=0 bash "$root/zone/tests/zone-tool-guards.sh" 2>&1)"
rc=$?
pass=0; fail=0

if [ "$rc" -eq 0 ]; then
  echo "ok   guards script exits 0 under landing environment"
  pass=$((pass + 1))
else
  echo "not ok guards script exits 0 under landing environment (exit $rc)"
  fail=$((fail + 1))
fi

if grep -q '^  FAIL ' <<<"$output"; then
  echo "not ok guards script has no FAIL lines under landing environment"
  fail=$((fail + 1))
else
  echo "ok   guards script has no FAIL lines under landing environment"
  pass=$((pass + 1))
fi

if [ "$fail" -ne 0 ]; then
  printf '%s\n' "$output"
fi
echo "== zone-tool-guards-landing-env: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
