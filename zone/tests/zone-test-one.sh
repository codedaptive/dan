#!/bin/bash
# zone/tests/zone-test-one.sh: zone.mk's zone-test-one and zone-test through MAKEFILES (as codeteam loads zone.mk), in
# scratch repos: a and c have no Makefile (keys end in owns=), b's own Makefile defines test-one. The queue stays out
# (CODETEAM_BUILDQ=/nonexistent, fake-launchctl, ZONE_JOB_WAIT=0: the job runs in-process); zone-job.sh and
# zone-job-mk.sh test the queue. A stub tmutil comes first on PATH (Time Machine guard, zone/docs/TESTING.md).
# Each row of CASES is one make run; its record, output and marker files are checked against the row.
# Validation only (R-29, R-33 item 1): every row runs real nested make and zone-tool commands.
set -u
if [ "${CODETEAM_TEST_GROUP:-unit}" != validation ]; then
  echo "skip zone-test-one.sh: every check runs real nested make and zone-tool commands: validation group only (R-29); run with CODETEAM_TEST_GROUP=validation make zone-test-one DIR=zone/tests/zone-test-one.sh"
  exit 0
fi
# The outer session's make, zone, queue, manifest, type-check and record-key variables must not leak into the scratch runs;
# the group variables (Stage 2 sets them) stay unexported so the children's record keys do not change. ZONE_CHECK=0
# below turns the type-check gate off (ZONE_CHECK_CMD is unset just below): the scratch repos have no type-check of their own.
unset MAKEFLAGS MFLAGS MAKELEVEL MAKEOVERRIDES DIR MAKEFILES PYTEST_ARGS CODETEAM_ZONE CODETEAM_OWNS CODETEAM_MANIFEST \
      ZONE ZONE_ROOT ZONE_TOOL ZONE_TEST ZONE_TEST_FLAGS CODETEAM_BUILDQ_TICKET CODETEAM_SLOT_HELD \
      CODETEAM_LANDING CODETEAM_KINDS_BY_NAME ZONE_CHECK_CMD CLASS ZONE_MK_LOADED \
      SWIFT_TEST_ARGS CARGO_TEST_ARGS ZONE_TEST_ONE_CMD ZONE_TEST_ONE_FLAGS
export -n GROUP CODETEAM_TEST_GROUP
here="$(cd "$(dirname "$0")/../.." && pwd)"
ZONE_MK="${ZONE_MK:-$here/zone/zone.mk}"   # may be set from outside to check another zone.mk
py=/opt/homebrew/bin/python3
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/stub"; printf '#!/bin/sh\nexit 0\n' > "$tmp/stub/tmutil"; chmod +x "$tmp/stub/tmutil"
export CODETEAM_HOME="$here" PYTHONDONTWRITEBYTECODE=1 PATH="$tmp/stub:$PATH" GIT_CEILING_DIRECTORIES="$tmp" \
       CODETEAM_QUEUE_DIR="$tmp/run/queue" CODETEAM_BUILDQ=/nonexistent CODETEAM_BUILDQ_LAUNCH="$here/zone/tests/fake-launchctl" \
       ZONE_JOB_WAIT=0 CODETEAM_BUILDQ_TICK=0.05 CODETEAM_BUILDQ_IDLE_EXIT=1 ZONE_CHECK=0
mk="$tmp/markers"; mkdir -p "$mk"   # markers live outside the repos: not part of the code hash
fail=0

repo() {  # $1 name, then pairs of path and content; commits them
  mkdir -p "$tmp/$1"; git -C "$tmp/$1" init -q; printf '__pycache__/\n.pytest_cache/\n' > "$tmp/$1/.gitignore"
  local r="$tmp/$1"; shift
  while [ "$#" -gt 0 ]; do mkdir -p "$(dirname "$r/$1")"; printf "$2" > "$r/$1"; chmod +x "$r/$1"; shift 2; done
  git -C "$r" add -A && git -C "$r" -c user.email=t@t -c user.name=t commit -qm init
}
repo a pkg/tests/test_ok.py 'def test_ok():\n    assert True\n' shpkg/tests/a.sh '#!/bin/bash\nexit 0\n' \
  bad/tests/test_bad.py 'def test_bad():\n    assert False\n' badsh/tests/b.sh '#!/bin/bash\nexit 1\n' \
  docs/README 'readme\n' README 'readme\n' \
  tests/run.sh "#!/bin/bash\ntouch $mk/run-sh-ran\n" tests/c.sh "#!/bin/bash\ntouch $mk/c-sh-ran\n"
repo b pkg/tests/test_ok.py "def test_ok():\n    open('$mk/b-pytest-ran', 'w').close()\n" \
  Makefile "test-one:\n\t@touch $mk/b-own-test-one\n"
repo c tests/unit/land-ok.py "open('$mk/c-unit-ran', 'w').close()\n" tests/unit/land-bad.py 'import sys\nsys.exit(1)\n' \
  tests/integration/land-int.py "open('$mk/c-int-ran', 'w').close()\n"

record() {  # $1 repo, $2 key ("" = the zone suite's .test-record.json), $3 field: the record's field, or NONE
  "$py" -I -c '
import json, pathlib, sys
root, key, field = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
paths = [root / ".test-record.json"] if not key else root.glob(".test-record-*.json")
for p in paths:
    r = json.loads(p.read_text()) if p.exists() else {}
    if r and (not key or (r.get("key") or "").strip() == key):
        print(r.get(field, "NONE")); sys.exit()
print("NONE")' "$1" "$2" "$3"
}

# repo|CODETEAM_OWNS in the env (- unset)|CODETEAM_TEST_GROUP (- unset)|make args (-C: run from $tmp)|exit (0|nz)|
# record key (suite = .test-record.json, - none)|record result|record salt|output holds|output lacks|marker made|
# marker not made|label. Order matters: 12-14 rerun unchanged code, so a record keyed or salted without
# CODETEAM_OWNS would replay an earlier answer; 14 starts from no suite record, so it runs before 6.
while IFS='|' read -r r owns group args want key wrec wsalt has lacks made notmade label <&3; do
  rm -f "$mk"/*
  e=("MAKEFILES=$ZONE_MK"); cwd="$tmp/$r"
  [ "$owns" = - ] || e+=("CODETEAM_OWNS=$owns")
  [ "$group" = - ] || e+=("CODETEAM_TEST_GROUP=$group")
  case "$args" in -C*) cwd="$tmp"; args="-C $tmp/$r ${args#-C}" ;; esac
  out="$(cd "$cwd" && env "${e[@]}" make --no-print-directory $args 2>&1)"; rc=$?
  why=""
  if [ "$want" = 0 ] && [ "$rc" -ne 0 ]; then why="exit $rc, want 0"; fi
  if [ "$want" = nz ] && [ "$rc" -eq 0 ]; then why="exit 0, want non-zero"; fi
  [ "$key" = suite ] && key=""
  if [ "$key" != - ]; then
    got="$(record "$tmp/$r" "$key" result)"; [ "$got" = "$wrec" ] || why="$why; record [$key] is $got, want $wrec"
  fi
  if [ "$wsalt" != - ]; then
    got="$(record "$tmp/$r" "" salt)"; [ "$got" = "$wsalt" ] || why="$why; suite record salt is $got, want $wsalt"
  fi
  [ "$has" = - ] || grep -q -- "$has" <<<"$out" || why="$why; output lacks $has"
  [ "$lacks" = - ] || ! grep -q -- "$lacks" <<<"$out" || why="$why; output holds $lacks"
  [ "$made" = - ] || [ -e "$mk/$made" ] || why="$why; $made not made"
  [ "$notmade" = - ] || [ ! -e "$mk/$notmade" ] || why="$why; $notmade made"
  if [ -z "$why" ]; then echo "ok   $label"
  else echo "FAIL $label: ${why#; }; output tail: $(tail -3 <<<"$out" | tr '\n' '|')"; fail=1; fi
done 3<<'CASES'
a|-|-|zone-test-one DIR=pkg|0|one pkg owns=|PASS|-|-|-|-|-|1 DIR=pkg passing pytest: PASS
a|-|-|zone-test-one DIR=shpkg|0|one shpkg owns=|PASS|-|-|-|-|-|2 DIR=shpkg passing shell test: PASS
a|-|-|zone-test-one DIR=bad|nz|one bad owns=|FAIL|-|test_bad|-|-|-|3 DIR=bad failing pytest: FAIL naming test_bad
a|-|-|zone-test-one DIR=badsh|nz|one badsh owns=|FAIL|-|b.sh|-|-|-|4 DIR=badsh failing shell test: FAIL naming b.sh
a|-|-|zone-test-one DIR=docs|0|one docs owns=|NO TESTS|-|-|-|-|-|5 DIR=docs (no tests): NO TESTS
a|-|-|zone-test-one DIR=nope|0|-|-|-|no tests|-|-|-|5 DIR=nope (missing): exit 0, no tests
a|pkg|-|zone-test CODETEAM_ZONE=. ZONE_TEST_FLAGS=--cached|0|suite|PASS|owns=pkg|-|-|-|-|14 zone-test --cached OWNS=pkg (env): PASS
a|pkg:bad|-|zone-test CODETEAM_ZONE=. ZONE_TEST_FLAGS=--cached|nz|suite|FAIL|owns=pkg:bad|test_bad|-|-|-|14 zone-test --cached OWNS=pkg:bad, unchanged code: runs, FAIL naming test_bad
a||-|zone-test CODETEAM_ZONE=. ZONE_TEST_FLAGS=--cached|nz|suite|FAIL|owns=|CODETEAM_OWNS|-|-|-|14 zone-test --cached OWNS empty, unchanged code: refused naming CODETEAM_OWNS
a|-|-|zone-test CODETEAM_ZONE=. CODETEAM_OWNS=pkg:shpkg:docs:README|0|suite|PASS|-|-|-|-|-|6 zone-test, owned entries pass: PASS
a|-|-|zone-test CODETEAM_ZONE=. CODETEAM_OWNS=pkg:bad|nz|suite|FAIL|-|-|-|-|-|6 zone-test, an owned entry fails: FAIL
a|-|-|zone-test-one DIR=tests|0|-|-|-|-|-|c-sh-ran|run-sh-ran|7 DIR=tests: c.sh runs, run.sh does not
a|-|-|zone-test-one DIR=pkg/tests/test_ok.py|0|one pkg/tests/test_ok.py owns=|PASS|-|-|-|-|-|8 DIR=<a .py file>: PASS
a|-|-|zone-test-one DIR=shpkg/tests/a.sh|0|one shpkg/tests/a.sh owns=|PASS|-|-|-|-|-|8 DIR=<a .sh file>: PASS
a|-|-|-C zone-test-one DIR=pkg/tests|0|one pkg/tests owns=|PASS|-|-|-|-|-|9 make -C <repo> from another folder (a fresh key): PASS
a|-|-|zone-test-one DIR=. CODETEAM_OWNS=|nz|-|-|-|CODETEAM_OWNS|-|-|-|10 DIR=. CODETEAM_OWNS= on the command line: refused naming CODETEAM_OWNS
a|pkg|-|zone-test-one DIR=.|0|-|-|-|-|-|-|-|12 DIR=. OWNS=pkg (env): exit 0
a|pkg:bad|-|zone-test-one DIR=.|nz|-|-|-|test_bad|-|-|-|12 DIR=. OWNS=pkg:bad, unchanged code: runs, fails naming test_bad
a|pkg:bad:badsh|-|zone-test-one DIR=. PYTEST_ARGS=-ktest_ok|0|one . owns=pkg:bad:badsh pytest=-ktest_ok|PASS|-|-|test_bad|-|-|12 DIR=. PYTEST_ARGS selects passing pytest and skips shell: PASS
a||-|zone-test-one DIR=.|nz|-|-|-|CODETEAM_OWNS|-|-|-|12 DIR=. OWNS empty, unchanged code: refused naming CODETEAM_OWNS
a|pkg|-|zone-test-one DIR=./|0|-|-|-|-|test_bad|-|-|13 DIR=./ OWNS=pkg: owned paths only
a||-|zone-test-one DIR=./|nz|-|-|-|CODETEAM_OWNS|-|-|-|13 DIR=./ OWNS empty: refused naming CODETEAM_OWNS
c|tests/unit/land-ok.py:tests/integration/land-*.py|unit|zone-test-one DIR=.|0|-|-|-|CODETEAM_TEST_GROUP=integration|-|c-unit-ran|c-int-ran|15 owned scripts, unit group: tests/unit's run, tests/integration's skipped with the command to run them
c|tests/unit/land-*.py|unit|zone-test-one DIR=.|nz|-|-|-|land-bad.py|-|-|-|15 an owned failing script: non-zero, names land-bad.py
c|tests/integration/land-*.py|integration|zone-test-one DIR=.|0|-|-|-|-|-|c-int-ran|-|15 owned scripts, integration group: tests/integration's run
b|-|-|zone-test-one DIR=pkg|0|one pkg|PASS|-|-|-|b-own-test-one|b-pytest-ran|11 own Makefile: its test-one runs, zone.mk's does not, key has no owns=
CASES
exit $fail
