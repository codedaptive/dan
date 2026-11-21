# hook: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# ---------------------------------------------------------------- the hook

HOOK = r'''#!/bin/sh
# codeteam-land: landing holds reviewed work; integration copies the proven base.
# For non-lab teams, the tool marker guards against manual moves; it is not authentication. The config hook
# (hook.codeteam-land.*) runs even where a repo sets core.hooksPath. It checks prepared
# ref transactions in every worktree and ignores transactions without a guarded ref.
[ "$1" = "prepared" ] || exit 0
input=$(cat)
case "$input" in GUARD_CASE) ;; *) exit 0;; esac
echo "$input" | while read -r old new ref; do
  case " GUARDED " in *" $ref "*) ;; *) continue;; esac
  case "$new" in 0000000000000000000000000000000000000000)
    # git pack-refs (auto gc) deletes the loose ref after writing it into packed-refs: the ref itself stays.
    # Only git's own packing, and only when packed-refs holds the ref at the same value (Kong F-2).
    case "$(ps -o args= -p $PPID 2>/dev/null)" in
      "git pack-refs"*|*"/git pack-refs"*|"git gc"*|*"/git gc"*|"git maintenance"*|*"/git maintenance"*)
        grep -qs "^$old $ref\$" "$(git rev-parse --git-common-dir)/packed-refs" && continue;; esac
    ;; esac
  # Ref packing also writes a copy at the same hash; a no-op changes no guarded branch.
  [ "$(git rev-parse -q --verify "$ref")" = "$new" ] && continue
  TOOL_RULE
  case "$new" in 0000000000000000000000000000000000000000)
    echo "$ref cannot be deleted" >&2; exit 1;; esac
  # A caller that gives no expected old value shows zeros here: read the ref itself (not yet moved in "prepared").
  case "$old" in 0000000000000000000000000000000000000000)
    old=$(git rev-parse -q --verify "$ref") || continue;; esac
  adopt="$(git rev-parse --git-common-dir)/codeteam-adopt"
  [ -f "$adopt" ] && [ "$(cat "$adopt")" = "$new" ] && continue      # codeteam-land migrate adopt (spec §11 step 3)
  git merge-base --is-ancestor "$old" "$new" || {
    echo "refused: $ref only moves forward, by a landing (spec v5)." >&2; exit 1; }
  MOVE_RULE
  for c in $(git rev-list --first-parent "$old..$new"); do
    git log -1 --format=%B "$c" | grep -qx "Landed-By: codeteam land-one" && continue
    case " ALLOWED " in *" $(git log -1 --format=%cn "$c") "*) continue;; esac
    echo "refused: $c is not a landing. $ref changes only through codeteam-land (spec v5)." >&2; exit 1
  done
done
'''
