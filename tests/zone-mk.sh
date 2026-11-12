#!/bin/bash
# zone.mk: zone-test and zone-test-one record nothing under make -n, -t or -q (GR1, 2026-10-25).
# zone-test and zone-test-one submit to the build queue with their class (#1189): checks 15 to 17.
set -u
# A session exports MAKEFILES (the live zone.mk), which make would read before the include below.
# A caller's CLASS (a runner's own class) would pick the class checks 15 to 17 read.
unset MAKEFILES CLASS
# Stage 2 (v5.2) sets GROUP and CODETEAM_TEST_GROUP: children must not inherit them or their record keys change.
# export -n keeps the outer values available to this script without exporting them.
export -n GROUP CODETEAM_TEST_GROUP
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
cat > "$W/zone-tool" <<'T'
#!/bin/bash
echo "$*" >> "$MARK"
T
chmod +x "$W/zone-tool"
cat > "$W/Makefile" <<M
include $HERE/zone/zone.mk
test-one:
	@true
M
fail=0
run() {  # $1 label, $2 expect (rec|none), rest: make args
  local label=$1 want=$2; shift 2
  export MARK="$W/mark.$label"; rm -f "$MARK"
  make -C "$W" --no-print-directory ZONE_TOOL="$W/zone-tool" ZONE_ROOT="$W" ZONE=z ZONE_TEST=true "$@" >/dev/null 2>&1
  local got=none; [ -s "$MARK" ] && got=rec
  if [ "$got" = "$want" ]; then echo "ok   $label"; else echo "FAIL $label: want $want, got $got"; fail=1; fi
}
for tgt in zone-test "zone-test-one DIR=pkg"; do
  t=${tgt%% *}
  run "$t-plain" rec $tgt
  run "$t-n" none -n $tgt
  run "$t-t" none -t $tgt
  run "$t-q" none -q $tgt
  run "$t-dry-run" none --dry-run $tgt
  run "$t-ignore-n-in-value" rec $tgt CARGO_TEST_ARGS=-n
  run "$t-s" rec -s $tgt
done
# The stub records the arguments make gave zone-tool: the target's class (#1189).
n=0
args_has() {  # $1 label, $2 text the arguments must hold, rest: make args
  local label=$1 text=$2; shift 2
  n=$((n+1)); export MARK="$W/args.$n"; rm -f "$MARK"
  make -C "$W" --no-print-directory ZONE_TOOL="$W/zone-tool" ZONE_ROOT="$W" ZONE=z ZONE_TEST=true "$@" >/dev/null 2>&1
  if grep -q -- "$text" "$MARK" 2>/dev/null; then echo "ok   $label"; else echo "FAIL $label: zone-tool got [$(cat "$MARK" 2>/dev/null)]"; fail=1; fi
}
args_has "15 zone-test submits class full" "job submit --class full" zone-test
args_has "16 zone-test-one submits class dev" "job submit --class dev" zone-test-one DIR=pkg
args_has "17 zone-test-one with CLASS=post submits class post" "job submit --class post" zone-test-one DIR=pkg CLASS=post
# warm in a tree whose session names no lane worktree and no exchange (an orchestrator's or a staff session's work
# order tree): it warms from the tree itself, where zone-tool keeps a build already there or clones the freshest
# sibling tree's, instead of refusing (Orc-Tessera #3953, 2026-11-12).
warm_check() {  # $1 label, $2 text zone-tool's arguments must hold, $3 CODETEAM_SWT (empty: unset)
  n=$((n+1)); export MARK="$W/args.$n"; rm -f "$MARK"
  local out rc
  out=$(env -u CODETEAM_SWT -u CODETEAM_EXCHANGE -u EXCHANGE -u WARM_FROM ${3:+CODETEAM_SWT=$3} \
    make -C "$W" --no-print-directory ZONE_TOOL="$W/zone-tool" ZONE_ROOT="$W" WARM_BUILD=0 warm 2>&1); rc=$?
  if [ "$rc" = 0 ] && grep -q -- "$2" "$MARK" 2>/dev/null; then echo "ok   $1"
  else echo "FAIL $1: exit $rc, output [$out], zone-tool got [$(cat "$MARK" 2>/dev/null)]"; fail=1; fi
}
warm_check "18 warm with no lane worktree or exchange warms from the tree itself" "warm --from $W --target cargo-target" ""
warm_check "19 warm in a lane session warms from the lane's worktree" "warm --from /x/lane --target cargo-target" /x/lane
exit $fail
