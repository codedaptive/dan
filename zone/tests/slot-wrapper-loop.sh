#!/bin/bash
# Two wrapper folders on PATH: with a real cargo behind them, it runs once and exits 7;
# without one, the wrapper exits nonzero with the no-real-cargo message, not a loop.
set -u
here="$(cd "$(dirname "$0")/../.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/A" "$tmp/B" "$tmp/R" "$tmp/home" "$tmp/queue"
for dir in A B; do
  cp "$here/bin/cargo" "$here/bin/swift" "$here/bin/xcodebuild" "$here/bin/codeteam-slot" "$tmp/$dir/"
  chmod +x "$tmp/$dir/"{cargo,swift,xcodebuild,codeteam-slot}
done
printf '#!/bin/sh\necho run >> "%s"\nexit 7\n' "$tmp/count" > "$tmp/R/cargo"
chmod +x "$tmp/R/cargo"
: > "$tmp/count"

# The exec chain keeps one pid, so killing it bounds even the wrapper loop.
bounded() {
  local path=$1 end=$((SECONDS + 20)) pid
  env -i HOME="$tmp/home" CODETEAM_QUEUE_DIR="$tmp/queue" PATH="$path" \
    "$tmp/A/cargo" --version >"$tmp/out" 2>"$tmp/err" &
  pid=$!
  while kill -0 "$pid" 2>/dev/null && [ "$SECONDS" -lt "$end" ]; do sleep 0.05; done
  if kill -0 "$pid" 2>/dev/null; then
    kill -9 "$pid" 2>/dev/null
    wait "$pid" 2>/dev/null
    return 124
  fi
  wait "$pid"
}

fail=0
while IFS='|' read -r kind path label; do
  bounded "$path"
  rc=$?
  if [ "$rc" = 124 ]; then
    echo "FAIL $label: wrapper did not finish within 20 s"
    fail=1
  elif [ "$kind" = real ] && [ "$rc" = 7 ] && [ "$(wc -l < "$tmp/count" | tr -d ' ')" = 1 ]; then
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
