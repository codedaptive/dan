#!/bin/bash
# Two wrapper folders on PATH: with a real cargo behind them, it runs once and exits 7;
# without one, the wrapper exits nonzero with the no-real-cargo message, not a loop.
# cargo --version is ungated: codeteam-slot imports its buildq package (linked beside each copy), then exits in
# PATH search or execs the tool before any queue code runs, so it needs no tmutil stub or runner.
# Validation group only (R-29, R-33 item 1): both cases run the real wrappers and codeteam-slot. Outside the
# validation group the file prints one skip line per case and sets nothing up.
if [ "${CODETEAM_TEST_GROUP:-unit}" != validation ]; then
  for l in "1 two wrappers reach real cargo once and propagate exit 7" "2 two wrappers without real cargo report its absence"; do
    echo "skip $l: validation group only (R-29); run with CODETEAM_TEST_GROUP=validation make zone-test-one DIR=zone/tests/slot-wrapper-loop.sh"
  done
  echo "slot-wrapper-loop: both cases skipped: validation group only (R-29)" >&2
  exit 0
fi
set -u
here="$(cd "$(dirname "$0")/../.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/A" "$tmp/B" "$tmp/R" "$tmp/home" "$tmp/queue"
mkdir -p "$tmp/share"
ln -s "$here/lib" "$tmp/lib"
cp "$here/share/codeteam_pid_alive.py" "$here/share/codeteam_buildq_labels.py" "$tmp/share/"
for dir in A B; do
  cp "$here/bin/cargo" "$here/bin/swift" "$here/bin/xcodebuild" "$here/bin/codeteam-slot" "$tmp/$dir/"
  chmod +x "$tmp/$dir/"{cargo,swift,xcodebuild,codeteam-slot}
  ln -s "$here/bin/buildq" "$tmp/$dir/buildq"
done
printf '#!/bin/sh\necho run >> "%s"\nexit 7\n' "$tmp/count" > "$tmp/R/cargo"
chmod +x "$tmp/R/cargo"
: > "$tmp/count"

fail=0
while IFS='|' read -r kind path label; do
  env -i HOME="$tmp/home" CODETEAM_QUEUE_DIR="$tmp/queue" PATH="$path" "$tmp/A/cargo" --version >"$tmp/out" 2>"$tmp/err"
  rc=$?
  if [ "$kind" = real ] && [ "$rc" = 7 ] && [ "$(wc -l < "$tmp/count" | tr -d ' ')" = 1 ]; then
    echo "ok   $label"
  elif [ "$kind" = missing ] && [ "$rc" != 0 ] && grep -Fq 'codeteam-slot: no real cargo' "$tmp/err"; then
    echo "ok   $label"
  else
    echo "FAIL $label: exit $rc, count $(wc -l < "$tmp/count" | tr -d ' '), stderr [$(cat "$tmp/err")]"
    fail=1
  fi
done <<EOF
real|$tmp/A:$tmp/B:$tmp/R:/usr/bin:/bin|1 two wrappers reach real cargo once and propagate exit 7
missing|$tmp/A:$tmp/B:/usr/bin:/bin|2 two wrappers without real cargo report its absence
EOF
exit "$fail"
