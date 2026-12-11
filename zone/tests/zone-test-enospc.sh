#!/bin/bash
# zone-tool test's BROKEN records (out of space, package resolution, build database in use) in a scratch git repo.
# Each row of CASES runs `zone-tool test --cached --key KEY -- sh -c CMD` RUNS times; CMD appends a line to $COUNT
# where the row counts runs (the counter is outside the repo, so it cannot change the code hash). A BROKEN record is
# never answered from (it runs again); an ordinary FAIL is. Case 5 (HUNG wins over an out-of-space signature) waits
# on a real clock: validation group only (rule 11, R-29).
# Failure messages mask the out-of-space phrases, so a failing check reads as FAIL, not as an out-of-space run, to the
# zone-tool run that runs this test.
set -u
# Stage 2 (v5.2) sets GROUP and CODETEAM_TEST_GROUP: children must not inherit them or their record keys change.
export -n GROUP CODETEAM_TEST_GROUP
here="$(cd "$(dirname "$0")/../.." && pwd)"
py=/opt/homebrew/bin/python3
tmp="$(cd "$(mktemp -d)" && pwd -P)"
trap 'rm -rf "$tmp"' EXIT
repo="$tmp/repo"
mkdir -p "$repo" && git -C "$repo" init -q && printf 'scratch\n' > "$repo/file" && git -C "$repo" add file &&
  git -C "$repo" -c user.name=test -c user.email=test@example.invalid commit -qm init
fail=0
bad() { echo "FAIL $1: $(printf '%s' "$2" | sed 's/[Ss][Pp][Aa][Cc][Ee]/sp@ce/g; s/[Ff][Uu][Ll][Ll]/f@ll/g')"; fail=1; }
zt() {  # $1 key, $2 command, rest: env assignments; sets out and rc
  local key=$1 cmd=$2; shift 2
  out="$(cd "$repo" && env -i PATH=/opt/homebrew/bin:/usr/bin:/bin HOME="$tmp" COUNT="$tmp/$key.count" "$@" \
    "$here/bin/zone-tool" test --cached --key "$key" -- sh -c "$cmd" 2>&1)"; rc=$?
}
record_check() {  # key, want result, reason prefix (- none), reason text, cap (yes: reason within 200 + prefix)
  "$py" -I -c '
import json, pathlib, sys
root, key, want, prefix, text, cap = sys.argv[1:]
for path in pathlib.Path(root).glob(".test-record-*.json"):
    rec = json.loads(path.read_text())
    if rec.get("key") == key:
        result, reason, errors = rec.get("result"), rec.get("reason", ""), []
        if result != want:
            errors.append(f"record result {result!r}, want {want!r}")
        if prefix != "-" and not (str(reason).startswith(prefix) and (text == "-" or text in reason)):
            errors.append(f"reason {reason!r}, want prefix {prefix!r} and {text!r}")
        if cap == "yes" and len(reason) > 200 + len(prefix):
            errors.append(f"reason is {len(reason)} long, over the 200 cap")
        print("; ".join(errors)); sys.exit(bool(errors))
print(f"record for {key!r} missing"); sys.exit(1)' "$repo" "$@"
}

# key|runs|exit|result|reason prefix|reason text|cap|runs counted (- unchecked)|stdout holds|stdout lacks|command|label
while IFS='|' read -r key runs want result prefix text cap count has lacks cmd label <&3; do
  exits=""
  for _ in $(seq "$runs"); do zt "$key" "$cmd"; [ "$rc" -eq "$want" ] || exits="$exits; exit $rc, want $want"; done
  errors="$(record_check "$key" "$result" "$prefix" "$text" "$cap")$exits"
  [ "$count" = - ] || [ "$(wc -l < "$tmp/$key.count" | tr -d ' ')" = "$count" ] || errors="$errors; ran other than $count times"
  [ "$has" = - ] || [[ "$out" == *"$has"* ]] || errors="$errors; stdout lacks $has"
  [ "$lacks" = - ] || [[ "$out" != *"$lacks"* ]] || errors="$errors; stdout holds $lacks"
  if [ -z "$errors" ]; then echo "ok   $label"; else bad "$label" "${errors#; } [$out]"; fi
done 3<<'CASES'
device|1|1|BROKEN|out of space: |NO SPACE LEFT ON DEVICE|-|-|zone-test: BROKEN (out of space)|-|echo NO SPACE LEFT ON DEVICE; exit 1|1 device signature
database|1|1|BROKEN|out of space: |Database Or Disk Is Full|-|-|zone-test: BROKEN (out of space)|-|echo Database Or Disk Is Full; exit 1|1 database signature
space|1|1|BROKEN|out of space: |Out Of Space|-|-|zone-test: BROKEN (out of space)|-|echo Out Of Space; exit 1|1 space signature
broken-rerun|2|1|BROKEN|-|-|-|2|-|already recorded|echo x >> "$COUNT"; echo No space left on device; exit 1|2 BROKEN reruns
plain-fail|2|1|FAIL|-|-|-|1|already recorded|-|echo x >> "$COUNT"; echo boom; exit 1|3 plain FAIL caches
early-line|1|1|BROKEN|out of space: |No space left on device|-|-|-|-|echo No space left on device; i=0; while [ "$i" -lt 200 ]; do echo filler; i=$((i + 1)); done; exit 1|4 a signature before 200 filler lines
success|1|0|PASS|-|-|-|-|-|-|echo out of space; exit 0|6 exit 0 wins
long-line|1|1|BROKEN|out of space: |No space left on device|yes|-|-|-|printf "%0300d" 0; echo No space left on device; exit 1|7 a signature after a 300-character prefix
dotted-i|1|1|BROKEN|out of space: |No space left on device|-|-|-|-|python3 -I -c 'import sys; sys.stdout.buffer.write(b"\xc4\xb0" * 300 + b"No space left on device" + b"x" * 300 + b"\n"); sys.exit(1)'|8 a signature after 300 dotted I (offsets from the original line)
resolve|2|74|BROKEN|package resolution: |-|-|2|zone-test: BROKEN (package resolution)|-|echo x >> "$COUNT"; echo "xcodebuild: error: Could not resolve package dependencies:"; exit 74|9 package resolution is BROKEN and reruns (moot #3858)
builddb|1|65|BROKEN|-|-|-|-|zone-test: BROKEN (build database in use)|-|echo "error: unable to attach DB: database is locked Possibly there are two concurrent builds running in the same filesystem location."; exit 65|10 build database in use is BROKEN (moot #3870)
CASES

if [ "${CODETEAM_TEST_GROUP:-unit}" = validation ]; then
  # A silent sleeping child after the signature; codeteam-land would read the nested HUNG marker as this step hanging,
  # so the output is captured.
  zt hung 'echo No space left on device; sleep 30' CODETEAM_HANG_WINDOW=1
  errors="$(record_check hung HUNG - - -)"
  grep -q '^zone-test: HUNG: ' <<<"$out" || errors="$errors; captured output lacks the HUNG marker"
  if [ "$rc" -ne 0 ] && [ -z "$errors" ]; then echo "ok   5 HUNG wins over an out-of-space signature"
  else bad "5 HUNG wins over an out-of-space signature" "exit $rc; $errors"; fi
else
  echo "skip 5 HUNG wins over an out-of-space signature: validation group only (R-29); run with CODETEAM_TEST_GROUP=validation make zone-test-one DIR=zone/tests/zone-test-enospc.sh"
fi
exit "$fail"
