#!/bin/bash
# zone.mk: zone-test and zone-test-one record nothing under make -n, -t or -q (GR1, 2026-10-25).
set -u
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
exit $fail
