#!/bin/bash
# zone-tool ledger outside a checkout, inside a scratch checkout and its linked worktree. Git's ceiling isolates the
# scratch folder; each run captures stdout and stderr separately, and the first run in each folder checks where it is
# (a non-git folder, or a git top inside the scratch tree), so the real worktree and the live checkout are never
# zone-tool's cwd.
# 1. Add writes the queued row in the non-git folder without errors.
# 2. Stage, add, first and ledger with no arguments show the requested order and worktree.
# 3. Close removes the row and records its worktree and timestamp.
# 4. Backlog defaults to the folder name.
# 5. Only the two ledger files exist in the non-git folder, with no .git.
# 6. A linked worktree: add then close write both files, and `git add -A` stages neither.
# 7. The common dir's info/exclude (every linked worktree shares it) holds /.ledger.md and /.ledger-closed exactly
#    once each after more ops; a last line without a trailing newline stays whole, earlier lines unchanged in order.
# 8. From a checkout's subfolder and its top, add writes at git top, and `git add -A` stages no ledger file.
# 9. CODETEAM_LEDGER_ROOT (a lane session's ledger folder) takes a write made from another folder, and
#    backlog names the zone after that folder.
# 10. It takes a close made from inside a checkout too, and the checkout's ledger is untouched.
# 11. Staging with - preserves an existing tree.
set -u
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY \
      GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_NAMESPACE GIT_PREFIX GIT_CEILING_DIRECTORIES \
      GIT_CONFIG GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT GIT_CONFIG_GLOBAL GIT_CONFIG_SYSTEM
unset MAKEFLAGS MFLAGS MAKELEVEL MAKEOVERRIDES DIR MAKEFILES CODETEAM_ZONE CODETEAM_OWNS CODETEAM_LEDGER_ROOT \
      ZONE ZONE_ROOT ZONE_TOOL ZONE_TEST ZONE_TEST_FLAGS
# Stage 2 (v5.2) sets GROUP and CODETEAM_TEST_GROUP: children must not inherit them or their record keys change.
export -n GROUP CODETEAM_TEST_GROUP
here="$(cd "$(dirname "$0")/../../.." && pwd)"
tmp="$(mktemp -d)" || exit 2
tmp="$(cd "$tmp" && pwd -P)"   # the realpath: git reports realpaths, so the prefix checks compare them
trap 'rm -rf "$tmp"' EXIT
export CODETEAM_HOME="$here" PYTHONDONTWRITEBYTECODE=1 GIT_CEILING_DIRECTORIES="$tmp" GIT_CONFIG_GLOBAL="$tmp/gitconfig" \
       GIT_CONFIG_NOSYSTEM=1
: > "$GIT_CONFIG_GLOBAL"; : > "$tmp/empty-ignore"
pass=0; fail=0; why=""
add_why() { why="${why:+$why; }$1"; }
finish() { if [ -z "$why" ]; then echo "ok   $1"; pass=$((pass+1)); else echo "FAIL $1: $why"; fail=$((fail+1)); fi; why=""; }

folder="$tmp/zonefolder"; repo="$tmp/repo"; W="$tmp/wt1"
mkdir -p "$folder" "$repo" || exit 2
git init -q "$repo" &&
  git -C "$repo" config user.name t && git -C "$repo" config user.email t@t &&
  git -C "$repo" config core.excludesFile "$tmp/empty-ignore" &&
  echo readme > "$repo/README" && git -C "$repo" add README && git -C "$repo" commit -qm init &&
  git -C "$repo" worktree add -q -b wt1 "$W" && mkdir -p "$repo/sub" || { echo "setup failed: scratch repo"; exit 2; }
EXCL="$(git -C "$W" rev-parse --path-format=absolute --git-common-dir)/info/exclude"
case "$EXCL" in "$tmp"/*) mkdir -p "$(dirname "$EXCL")" ;; *) echo "setup failed: $EXCL is outside the scratch tree"; exit 2;; esac

out=""; checked=""   # checked: the folders whose git top zt has already checked, each as |dir|
zt() {  # $1 dir, rest: zone-tool arguments; a non-zero exit or any stderr is a finding
  local dir=$1 top; shift
  # No case makes or removes a git checkout, so a folder's top is the same on every call: one git spawn per folder.
  if [[ $checked != *"|$dir|"* ]]; then
    if top="$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null)"; then
      case "$top" in "$tmp"/*) ;; *) echo "refusing zone-tool: $dir has top [$top], outside $tmp"; exit 3;; esac
    fi
    checked="$checked|$dir|"
  fi
  (cd "$dir" && /opt/homebrew/bin/python3 "$here/bin/zone-tool" "$@") > "$tmp/stdout" 2> "$tmp/stderr"
  local rc=$?
  out="$(cat "$tmp/stdout")"
  [ "$rc" -eq 0 ] || add_why "$* exit $rc"
  [ ! -s "$tmp/stderr" ] || add_why "$* stderr: $(cat "$tmp/stderr")"
}
is() { printf "$2" | cmp -s "$1" - || add_why "$1 is not $(printf '%q' "$2")"; }   # $1 file, $2 its whole content
once() { for p in /.ledger.md /.ledger-closed; do   # each ledger line exactly once in info/exclude
  [ "$(grep -cxF -e "$p" "$EXCL")" = 1 ] || add_why "$p is not on exactly one line of $EXCL"; done; }
unstaged() {  # $1 checkout: `git add -A` stages no ledger file
  local listing; listing="$(git -C "$1" add -A && git -C "$1" diff --cached --name-only)" || { add_why "git add -A failed in $1"; return; }
  ! grep -xF -e .ledger.md -e .ledger-closed <<<"$listing" >/dev/null || add_why "git add -A stages a ledger file in $1"
}
closed() { grep -Eq "^$2 · $3 · [0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}\$" "$1/.ledger-closed" 2>/dev/null ||
  add_why "$1 lacks the closed $2 row"; ! grep -q "^$2 · " "$1/.ledger.md" 2>/dev/null || add_why "$1 still holds $2"; }

zt "$folder" ledger add r1; is "$folder/.ledger.md" 'r1 · queued · -\n'; finish "1 non-git add writes queued row"
zt "$folder" ledger stage r1 lead wtA; zt "$folder" ledger add r2; zt "$folder" ledger first r2; zt "$folder" ledger
is "$tmp/stdout" 'r2 · queued · -\nr1 · lead · wtA\n'; finish "2 stage add first and list"
zt "$folder" ledger close r1; closed "$folder" r1 wtA; [ -f "$folder/.ledger.md" ] || add_why "open ledger missing"
finish "3 close records and removes r1"
zt "$folder" backlog
case "$out" in 'zonefolder: now r2 '*) ;; *) add_why "backlog does not show zonefolder and r2: $out";; esac
finish "4 backlog defaults to folder name"
ls -A "$folder" > "$tmp/files"; is "$tmp/files" '.ledger-closed\n.ledger.md\n'; finish "5 only ledger files created without git"

zt "$W" ledger add w1; zt "$W" ledger close w1
[ -e "$W/.ledger.md" ] && [ -e "$W/.ledger-closed" ] || add_why "both ledger files not written in the linked worktree"
unstaged "$W"; finish "6 linked worktree: add then close write both files; git add -A stages neither"
zt "$W" ledger add w2; zt "$W" ledger close w2; once
printf '# lead\n# mid\nkeep-me' > "$EXCL"   # no trailing newline on the last line
zt "$W" ledger add w3; once
grep -vxF -e /.ledger.md -e /.ledger-closed "$EXCL" > "$tmp/rest"; is "$tmp/rest" '# lead\n# mid\nkeep-me\n'
finish "7 common info/exclude holds each ledger line once; a pre-existing last line without a newline stays whole"

zt "$repo/sub" ledger add s1; is "$repo/.ledger.md" 's1 · queued · -\n'
[ ! -e "$repo/sub/.ledger.md" ] || add_why "ledger written in the subfolder"
zt "$repo" ledger add m1; grep -q '^m1 · ' "$repo/.ledger.md" || add_why "m1 not written at the top"
unstaged "$repo"; finish "8 checkout subfolder and top write at git top; git add -A stages neither"

export CODETEAM_LEDGER_ROOT="$tmp/lane"; mkdir -p "$tmp/lane/ledger" || exit 2
zt "$tmp/lane/ledger" ledger add L1; is "$tmp/lane/.ledger.md" 'L1 · queued · -\n'
[ ! -e "$tmp/lane/ledger/.ledger.md" ] || add_why "ledger written in the cwd, not the named folder"
zt "$tmp/lane/ledger" backlog
case "$out" in 'lane: now L1 '*) ;; *) add_why "backlog does not name the lane folder and L1: $out";; esac
finish "9 a named ledger folder takes a write from another folder, and backlog names it"
cp "$repo/.ledger.md" "$tmp/checkout-ledger"
zt "$repo/sub" ledger close L1; closed "$tmp/lane" L1 -; [ -f "$tmp/lane/.ledger.md" ] || add_why "the named ledger is missing"
cmp -s "$repo/.ledger.md" "$tmp/checkout-ledger" || add_why "the checkout's ledger changed"
[ ! -e "$repo/.ledger-closed" ] || add_why "close written at the checkout's top"
unset CODETEAM_LEDGER_ROOT
finish "10 a named ledger folder takes a close from inside a checkout"

zt "$folder" ledger add r3; zt "$folder" ledger stage r3 lead wtX; zt "$folder" ledger stage r3 review -
grep -qxF 'r3 · review · wtX' "$folder/.ledger.md" || add_why "expected r3 · review · wtX, got $(grep '^r3 · ' "$folder/.ledger.md")"
finish "11 staging with - preserves an existing tree"

echo "== zone-tool-ledger-folder: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
