#!/bin/bash
# zone-tool check skips deleted and ignored Python files, but reports syntax errors in tracked and untracked files.
# Integration: it runs real git and zone-tool processes.
set -u
unset MAKEFLAGS MFLAGS MAKELEVEL MAKEOVERRIDES DIR MAKEFILES ZONE_CHECK ZONE_CHECK_CMD CODETEAM_OWNS CODETEAM_MANIFEST \
      CODETEAM_BUILDQ_TICKET CODETEAM_LANDING ZONE_WHOLE_BUDGET
export -n GROUP CODETEAM_TEST_GROUP
HERE=$(cd "$(dirname "$0")/../../.." && pwd)
W=$(mktemp -d)
trap 'rm -r "$W"' EXIT
export GIT_CEILING_DIRECTORIES="$W" PYTHONDONTWRITEBYTECODE=1
R="$W/repo"
mkdir -p "$R/clean" "$R/mixed" && printf 'x = 1\n' > "$R/clean/deleted.py" &&
  printf 'x = 1\n' > "$R/mixed/z_deleted.py" && printf 'def broken(:\n' > "$R/mixed/bad.py" &&
  printf 'scratch/\n' > "$R/.gitignore" && git -C "$R" init -q && git -C "$R" add -A &&
  git -C "$R" -c user.email=t@t -c user.name=t commit -qm init &&
  rm "$R/clean/deleted.py" "$R/mixed/z_deleted.py" && mkdir -p "$R/untracked" "$R/scratch" &&
  printf 'def broken(:\n' > "$R/untracked/bad.py" && printf 'def broken(:\n' > "$R/scratch/bad.py" || exit 1
cd "$R" || exit 1
export ZONE_CHECK_CMD="$HERE/bin/py-syntax-check"
fail=0
while IFS='|' read -r label dir want text <&3; do
  rm -f "$R/.git/codeteam-test-guards.json"
  out=$("$HERE/bin/zone-tool" check "$dir" 2>&1); rc=$?
  if [ "$rc" -eq "$want" ] && { [ "$text" = - ] || [[ "$out" == *"$text"* ]]; } && [[ "$out" != *Traceback* ]]; then
    echo "ok   $label"
  else
    echo "FAIL $label: exit=$rc, wanted exit=$want, text $text; output: $(tail -2 <<<"$out" | tr '\n' '|')"
    fail=1
  fi
done 3<<'CASES'
deleted tracked Python file|clean|0|-
syntax error beside deleted tracked Python file|mixed|1|mixed/bad.py
syntax error in untracked Python file|untracked|1|untracked/bad.py
ignored untracked Python file|scratch|0|-
CASES
exit "$fail"
