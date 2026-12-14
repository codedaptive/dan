#!/bin/bash
# zone-tool check's DIR scope, cache, root owns and argv, and the pre-test guard, in a scratch repository: a/ and c/
# are clean, b/bad.py has a syntax error. zone.mk's make check fallback is test_zone_check_linter.py's.
set -u
unset MAKEFLAGS MFLAGS MAKELEVEL MAKEOVERRIDES DIR MAKEFILES ZONE_CHECK ZONE_CHECK_CMD CODETEAM_OWNS CODETEAM_MANIFEST \
      CODETEAM_BUILDQ_TICKET CODETEAM_LANDING ZONE_WHOLE_BUDGET
# Stage 2 (v5.2) sets GROUP and CODETEAM_TEST_GROUP: children must not inherit them or their record keys change.
export -n GROUP CODETEAM_TEST_GROUP
HERE=$(cd "$(dirname "$0")/../../.." && pwd)
W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT
export GIT_CEILING_DIRECTORIES="$W" PYTHONDONTWRITEBYTECODE=1 CHECK_LOG="$W/check.log"
R="$W/repo"
mkdir -p "$R/a" "$R/b" "$R/c" && printf 'x = 1\n' > "$R/a/ok.py" && printf 'def broken(:\n' > "$R/b/bad.py" &&
  printf 'x = 2\n' > "$R/c/ok.py" && git -C "$R" init -q && git -C "$R" add -A &&
  git -C "$R" -c user.email=t@t -c user.name=t commit -qm init || exit 1
printf '#!/bin/sh\nprintf "%%s\\n" "$#" "$@" > "$CHECK_LOG"\n' > "$W/recorder"   # logs its argument count and arguments
chmod +x "$W/recorder"
cd "$R" || exit 1
fail=0

# label|CODETEAM_OWNS (- unset)|check command (py: bin/py-syntax-check, rec: the recorder)|DIR|clear the cached
# results first (y|n)|exit|output holds (- nothing)|recorder log, lines joined by spaces (- unchecked, none: not run)
while IFS='|' read -r label owns cmd dir clear want text log <&3; do
  [ "$clear" = y ] && rm -f "$R/.git/codeteam-test-guards.json"
  rm -f "$CHECK_LOG"
  if [ "$owns" = - ]; then unset CODETEAM_OWNS; else export CODETEAM_OWNS="$owns"; fi
  if [ "$cmd" = py ]; then export ZONE_CHECK_CMD="$HERE/bin/py-syntax-check"; else export ZONE_CHECK_CMD="$W/recorder"; fi
  out=$("$HERE/bin/zone-tool" check "$dir" 2>&1); rc=$?
  got=none; [ -f "$CHECK_LOG" ] && got=$(tr '\n' ' ' < "$CHECK_LOG") && got=${got% }
  if [ "$rc" -eq "$want" ] && { [ "$text" = - ] || [[ "$out" == *"$text"* ]]; } && { [ "$log" = - ] || [ "$got" = "$log" ]; }
  then echo "ok   $label"
  else echo "FAIL $label: exit=$rc, log=[$got], wanted exit=$want, text $text, log [$log]; output: $(tail -2 <<<"$out" | tr '\n' '|')"; fail=1; fi
done 3<<'CASES'
1 check a ignores syntax error outside DIR|-|py|a|y|0|-|-
2 check b reports its syntax error|-|py|b|y|1|b/bad.py|-
3 cache: a initially clean|-|py|a|y|0|-|-
3 cache: b fails after a|-|py|b|n|1|b/bad.py|-
3 cache: a remains clean after b|-|py|a|n|0|-|-
4 root . checks owned a:c|a:c|py|.|y|0|-|-
4 root ./ checks owned a:c|a:c|py|./|n|0|-|-
4 root owns change includes bad b|a:b|py|.|n|1|b/bad.py|-
4 root empty owns checks whole repo||py|.|n|1|b/bad.py|-
5 argv: a is one argument||rec|a|y|0|-|1 a
5 argv: root owned paths are separate arguments|a:c|rec|.|y|0|-|2 a c
5 argv: root glob expands in sorted order|[ca]|rec|.|y|0|-|2 a c
5 argv: empty owns passes no arguments||rec|.|y|0|-|0
5 argv: unmatched owns skips command|nosuch|rec|.|y|0|-|none
CASES

# 7: the guard before a test run checks the run's DIR only: one a runs, one b is refused naming b/bad.py.
export ZONE_CHECK_CMD="$HERE/bin/py-syntax-check"; unset CODETEAM_OWNS
rm -f "$R/.git/codeteam-test-guards.json"
/opt/homebrew/bin/python3 - "$HERE" "$R" <<'PY' || fail=1
import os, sys
from pathlib import Path
sys.path[:0] = [sys.argv[1] + '/share', sys.argv[1] + '/zone', sys.argv[1] + '/lib']
from zone_tool.code_hash import code_hash
from zone_tool.guard_run import guard_run
from zone_tool.snapshot import snapshot
root = Path(sys.argv[2]); os.chdir(root)
h = code_hash(root, None, snapshot(root))
a, b = guard_run(root, 'one a', h, False), guard_run(root, 'one b', h, False) or ''
checks = (('7 guard: one a allowed', a is None), ('7 guard: one b refused with syntax error', 'REFUSED' in b and 'b/bad.py' in b))
for label, good in checks:
    print(('ok   ' if good else 'FAIL ') + label + ('' if good else f': a={a!r} b={b!r}'))
sys.exit(not all(good for _, good in checks))
PY
exit "$fail"
