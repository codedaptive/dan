#!/bin/bash
# zone.mk's targets, run by make against a stub zone-tool that records the arguments make gave it (and, when
# ZONE_CHECK_TARGET is set, its value, unchanged, in $MARK.target). Each row of ROWS:
# its label, the environment (VAR=value words), make's arguments, and what the stub got: rec (a call), none (no call),
# has / lacks TEXT, once TEXT (exactly once), warm TEXT (has it, and make exits 0), or plain / suite (the same as
# zone-test-one DIR=pkg / zone-test with nothing set); target VALUE (make exits 0, the stub got `check pkg`, and
# ZONE_CHECK_TARGET reached it as exactly VALUE); or gone DIR, which checks the tree, not the stub: DIR, made
# before make runs, is absent after it.
# zone-test and zone-test-one record nothing under make -n, -t or -q (GR1, 2026-10-25). 15-17: each submits to the
# build queue with its class (#1189). 18-19: warm in a tree whose session names no lane worktree and no exchange (an
# orchestrator's or a staff session's work order tree) warms from the tree itself (Orc-Tessera #3953, 2026-11-12).
# 20-31: each name in ZONE_TEST_KEY_VARS that is set adds env:NAME=value to zone-test-one's key and zone-test's salt,
# so a run with it on is never answered by a record made with it off (Orc-Moot #3989, D353). 32-36: a calling zone's
# RIT step exports CODETEAM_RIT_SELECTOR (D525): a RIT-only run never shares a record with a whole one.
# 37: zone-clean removes a populated DerivedData folder from the tree root. The last two rows: zone-check passes a
# command-line TARGET to zone-tool unchanged, a single quote in it included.
set -u
# A session exports MAKEFILES (the live zone.mk), which make would read before the include below. A caller's CLASS
# (a runner's own class) would pick the class rows 15 to 17 read. A RIT step exports CODETEAM_RIT_SELECTOR to the
# tests it runs (D525); it would add a word to every key below. The rows set the rest themselves.
unset MAKEFILES CODETEAM_MANIFEST CLASS CODETEAM_KINDS_BY_NAME CODETEAM_RIT_SELECTOR MOOT_X CODETEAM_SWT CODETEAM_EXCHANGE EXCHANGE WARM_FROM
# Stage 2 (v5.2) sets GROUP and CODETEAM_TEST_GROUP: children must not inherit them or their record keys change.
# export -n keeps the outer values available to this script without exporting them.
export -n GROUP CODETEAM_TEST_GROUP
HERE=$(cd "$(dirname "$0")/../../.." && pwd)
setup() {
  W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
  printf '#!/bin/bash\necho "$*" >> "$MARK"\nif [ "${ZONE_CHECK_TARGET+x}" = x ]; then printf "%%s" "$ZONE_CHECK_TARGET" > "$MARK.target"; fi\n' > "$W/zone-tool"
  chmod +x "$W/zone-tool"
  printf 'include %s/zone/zone.mk\ntest-one:\n\t@true\n' "$HERE" > "$W/Makefile"
  printf 'include %s/zone/zone.mk\nZONE_TEST_KEY_VARS = MOOT_X\ntest-one:\n\t@true\n' "$HERE" > "$W/Makefile.decl"
  export MARK="$W/mark"
}
setup
mk() {  # $1 the environment, rest: make's arguments; sets rc and got (what the stub got, empty for no call)
  local e=$1; shift
  rm -f "$MARK" "$MARK.target"
  env $e make -C "$W" --no-print-directory ZONE_TOOL="$W/zone-tool" ZONE_ROOT="$W" ZONE=z ZONE_TEST=true WARM_BUILD=0 "$@" > /dev/null 2>&1
  rc=$?
  got=$(cat "$MARK" 2>/dev/null)
}
mk "" zone-test-one DIR=pkg; plain=$got
mk "" zone-test; suite=$got
fail=0
while IFS='|' read -r label e args op want _ <&3; do  # a | ends a want that ends in a space
  if [ "$op" = gone ]; then mkdir -p "$W/$want"; echo data > "$W/$want/file"; fi
  mk "$e" $args
  case $op in
    rec) [ -n "$got" ] ;;
    none) [ -z "$got" ] ;;
    has) case "$got" in *"$want"*) true ;; *) false ;; esac ;;
    lacks) case "$got" in *"$want"*) false ;; *) true ;; esac ;;
    once) [ "$(grep -o -- "$want" <<< "$got" | wc -l | tr -d ' ')" = 1 ] ;;
    warm) [ "$rc" = 0 ] && case "$got" in *"$want"*) true ;; *) false ;; esac ;;
    gone) [ ! -e "$W/$want" ] ;;
    plain) [ "$got" = "$plain" ] ;;
    suite) [ "$got" = "$suite" ] ;;
    target) [ "$rc" = 0 ] && [ "$got" = 'check pkg' ] && [ "$(cat "$MARK.target" 2>/dev/null)" = "$want" ] ;;
  esac && echo "ok   $label" || { echo "FAIL $label: $op [$want], exit $rc, zone-tool got [$got]"; fail=1; }
done 3<<ROWS
zone-test-plain||zone-test|rec|
zone-test-n||-n zone-test|none|
zone-test-t||-t zone-test|none|
zone-test-q||-q zone-test|none|
zone-test-dry-run||--dry-run zone-test|none|
zone-test-ignore-n-in-value||zone-test CARGO_TEST_ARGS=-n|rec|
zone-test-s||-s zone-test|rec|
zone-test-one-plain||zone-test-one DIR=pkg|rec|
zone-test-one-n||-n zone-test-one DIR=pkg|none|
zone-test-one-t||-t zone-test-one DIR=pkg|none|
zone-test-one-q||-q zone-test-one DIR=pkg|none|
zone-test-one-dry-run||--dry-run zone-test-one DIR=pkg|none|
zone-test-one-ignore-n-in-value||zone-test-one DIR=pkg CARGO_TEST_ARGS=-n|rec|
zone-test-one-s||-s zone-test-one DIR=pkg|rec|
15 zone-test submits class full||zone-test|has|job submit --class full
16 zone-test-one submits class dev||zone-test-one DIR=pkg|has|job submit --class dev
17 zone-test-one with CLASS=post submits class post||zone-test-one DIR=pkg CLASS=post|has|job submit --class post
18 warm with no lane worktree or exchange warms from the tree itself||warm|warm|warm --from $W --target cargo-target
19 warm in a lane session warms from the lane's worktree|CODETEAM_SWT=/x/lane|warm|warm|warm --from /x/lane --target cargo-target
20 a named variable left unset keeps the key byte for byte||zone-test-one DIR=pkg ZONE_TEST_KEY_VARS=MOOT_X|plain|
21 set on make's command line, it keys the record||zone-test-one DIR=pkg ZONE_TEST_KEY_VARS=MOOT_X MOOT_X=1|has|--key one pkg   env:MOOT_X=1 |
22 set in the environment, it keys the record too|MOOT_X=1|zone-test-one DIR=pkg ZONE_TEST_KEY_VARS=MOOT_X|has|env:MOOT_X=1
23 the repo's own Makefile can name it, after zone.mk||-f Makefile.decl zone-test-one DIR=pkg MOOT_X=1|has|env:MOOT_X=1
24 zone-test gets no salt without it||zone-test ZONE_TEST_KEY_VARS=MOOT_X|lacks|--salt
25 and the word as its salt with it||zone-test ZONE_TEST_KEY_VARS=MOOT_X MOOT_X=1|has|--salt env:MOOT_X=1 |
26 kinds on command line adds the suite salt||zone-test CODETEAM_KINDS_BY_NAME=1|has|--salt env:CODETEAM_KINDS_BY_NAME=1 |
27 kinds in the environment adds the suite salt|CODETEAM_KINDS_BY_NAME=1|zone-test|has|--salt env:CODETEAM_KINDS_BY_NAME=1 |
28 listing kinds does not duplicate the suite salt|CODETEAM_KINDS_BY_NAME=1|zone-test ZONE_TEST_KEY_VARS=CODETEAM_KINDS_BY_NAME|has|--salt env:CODETEAM_KINDS_BY_NAME=1 --
29 empty kinds keeps the suite arguments||zone-test CODETEAM_KINDS_BY_NAME=|suite|
30 zero kinds keeps the suite arguments||zone-test CODETEAM_KINDS_BY_NAME=0|suite|
31 yes kinds keeps the suite arguments||zone-test CODETEAM_KINDS_BY_NAME=yes|suite|
32 an empty RIT selector keeps the key byte for byte||zone-test-one DIR=pkg CODETEAM_RIT_SELECTOR=|plain|
33 a RIT selector in the environment keys the record|CODETEAM_RIT_SELECTOR=rit_|zone-test-one DIR=pkg|has|--key one pkg   env:CODETEAM_RIT_SELECTOR=rit_ |
34 listed in ZONE_TEST_KEY_VARS it keys the record once|CODETEAM_RIT_SELECTOR=rit_|zone-test-one DIR=pkg ZONE_TEST_KEY_VARS=CODETEAM_RIT_SELECTOR|once|CODETEAM_RIT_SELECTOR
35 it comes after the kinds word|CODETEAM_RIT_SELECTOR=rit_|zone-test-one DIR=pkg CODETEAM_KINDS_BY_NAME=1|has|env:CODETEAM_KINDS_BY_NAME=1 env:CODETEAM_RIT_SELECTOR=rit_ |
36 it salts the suite|CODETEAM_RIT_SELECTOR=rit_|zone-test|has|--salt env:CODETEAM_RIT_SELECTOR=rit_ |
37 zone-clean removes DerivedData||zone-clean|gone|DerivedData
zone-check-target||zone-check DIR=pkg TARGET=x86_64-unknown-linux-gnu|target|x86_64-unknown-linux-gnu
zone-check-target-single-quote||zone-check DIR=pkg TARGET=x'y|target|x'y
ROWS
exit $fail
