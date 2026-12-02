#!/bin/bash
# zone/tests/integration/zone-tool-any-python.sh: zone-tool still works when its shebang (`#!/usr/bin/env python3`) starts it on
# the system Python 3.9, as the push gate does under PATH=/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin: it re-runs
# itself under the first Python 3.11+ it finds (ruling #931), so `test-one .` with CODETEAM_OWNS globs (glob.glob's
# root_dir needs 3.10) runs clean. The info line says which python3 that PATH starts it on (never a check: on 3.10+
# the rows do not start on an old Python). Each row of CASES is one run in a scratch repo; before the rows, the test
# checks once that the repo's git top is inside the scratch tree, so the real worktree is never zone-tool's cwd.
set -u
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY \
      GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_NAMESPACE GIT_PREFIX GIT_CEILING_DIRECTORIES \
      GIT_CONFIG GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT GIT_CONFIG_GLOBAL GIT_CONFIG_SYSTEM
# ZONE_PYTHON is cleared too: zone-tool's pytest children run on its default, /opt/homebrew/bin/python3.
unset MAKEFLAGS MFLAGS MAKELEVEL MAKEOVERRIDES DIR MAKEFILES CODETEAM_ZONE CODETEAM_OWNS CODETEAM_MANIFEST \
      ZONE ZONE_ROOT ZONE_TOOL ZONE_TEST ZONE_TEST_FLAGS ZONE_PYTHON
# Stage 2 (v5.2) sets GROUP and CODETEAM_TEST_GROUP: children must not inherit them or their record keys change.
export -n GROUP CODETEAM_TEST_GROUP
here="$(cd "$(dirname "$0")/../../.." && pwd)"
P=/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin
tmp="$(mktemp -d)" || exit 2
tmp="$(cd "$tmp" && pwd -P)"   # the realpath: git reports realpaths, so the prefix check compares them
trap 'rm -rf "$tmp"' EXIT
export CODETEAM_HOME="$here" PYTHONDONTWRITEBYTECODE=1 GIT_CEILING_DIRECTORIES="$tmp" GIT_CONFIG_GLOBAL="$tmp/gitconfig" \
       GIT_CONFIG_NOSYSTEM=1
: > "$GIT_CONFIG_GLOBAL"
pass=0; fail=0

# pkg (passing pytest), shpkg (passing shell test), bad (failing pytest)
R="$tmp/repo"
mkdir -p "$R/pkg" "$R/shpkg/tests" "$R/bad" && printf '__pycache__/\n.pytest_cache/\n' > "$R/.gitignore" &&
  printf 'def test_ok():\n    assert True\n' > "$R/pkg/test_ok.py" && printf '#!/bin/bash\nexit 0\n' > "$R/shpkg/tests/a.sh" &&
  printf 'def test_bad():\n    assert False\n' > "$R/bad/test_bad.py" && git -C "$R" init -q && git -C "$R" add -A &&
  git -C "$R" -c user.name=t -c user.email=t@t commit -qm init || { echo "setup failed: scratch repo"; exit 2; }
top="$(cd "$R" && git rev-parse --show-toplevel 2>/dev/null)"
case "$top" in "$tmp"/*) ;; *) echo "refusing zone-tool: $R has top [$top], outside $tmp"; exit 3;; esac

echo "info: python3 under PATH=$P is $(env PATH="$P" python3 -c 'import sys; print(sys.executable, sys.version.split()[0])' 2>&1)"

# CODETEAM_OWNS|exit (0|nz)|pkg's test runs|shpkg's test runs|test_bad named (yes|no|- unchecked)|label
while IFS='|' read -r owns status pkg shpkg badtest label <&3; do
  out="$(cd "$R" && env PATH="$P" CODETEAM_OWNS="$owns" "$here/bin/zone-tool" test-one . 2>&1)"; rc=$?
  why=""
  if [ "$status" = 0 ]; then [ "$rc" -eq 0 ] || why="$why; exit $rc, want 0"
  else [ "$rc" -ne 0 ] || why="$why; exit 0, want non-zero"; fi
  ! grep -qF Traceback <<<"$out" || why="$why; Traceback in the output"
  [ "$pkg" != yes ] || grep -qF 'ok   pkg' <<<"$out" || why="$why; pkg's test did not run"
  [ "$shpkg" != yes ] || grep -qF 'ok   shpkg/tests/a.sh' <<<"$out" || why="$why; shpkg's test did not run"
  [ "$badtest" != yes ] || grep -qF test_bad <<<"$out" || why="$why; output does not name test_bad"
  [ "$badtest" != no ] || ! grep -qF test_bad <<<"$out" || why="$why; bad's test ran"
  if [ -z "$why" ]; then echo "ok   $label"; pass=$((pass+1))
  else echo "FAIL $label: ${why#; }; output tail: $(tail -2 <<<"$out" | tr '\n' '|')"; fail=$((fail+1)); fi
done 3<<'CASES'
pkg:sh*|0|yes|yes|no|2 CODETEAM_OWNS=pkg:sh*: exit 0, no Traceback, pkg and shpkg run, bad does not
pkg:ba*|nz|-|-|yes|3 CODETEAM_OWNS=pkg:ba*: non-zero exit, no Traceback, output names test_bad
pkg:nomatch*|0|-|-|-|4 CODETEAM_OWNS=pkg:nomatch*: exit 0, no Traceback (a glob that matches nothing is not an error)
pkg/|0|yes|-|-|5 CODETEAM_OWNS=pkg/ (trailing slash): exit 0, no Traceback, pkg's test runs
CASES

echo "== zone-tool-any-python: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
