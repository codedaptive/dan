#!/bin/bash
# codeteam's v5.5 branch audit and backup sweep cases: cases that need no team, run apart from tests/run.sh. It sets
# up through tests/runtime/run-setup.sh (its own scratchpad/tests-$$), and CODETEAM_RIT_SELECTOR picks among its cases
# as it does on run.sh.
source "$(cd "$(dirname "$0")" && pwd)/run-setup.sh"

# --- v5.5 branch audit distinguishes a lagging backup from divergent or missing copies, and reports a backup whose
# branch is gone; the sweep deletes such a backup once it has landed
BA_DIR="$T/backup-audit"
BA_REPO="$BA_DIR/clone"
BA_ORIGIN="$BA_DIR/origin.git"
BA_ROOT="$BA_DIR/worktree-root"
mkdir -p "$BA_DIR" "$BA_ROOT/team"
git init -q --bare -b develop "$BA_ORIGIN"
git clone -q "$BA_ORIGIN" "$BA_REPO" 2>/dev/null
git -C "$BA_REPO" checkout -q -b develop
echo base > "$BA_REPO/file"
git -C "$BA_REPO" add file
G -C "$BA_REPO" commit -qm base
git -C "$BA_REPO" push -q origin develop
git -C "$BA_REPO" branch zone/x
BA_BASE=$(git -C "$BA_REPO" rev-parse develop)
cat > "$BA_ROOT/team/team.json" <<'EOJ'
{"lanes": {"x": {"path": "."}}}
EOJ
cat > "$BA_DIR/v54.toml" <<EOT
product = "backup-audit"
repo = "$BA_REPO"
base = "develop"
worktree_root = "$BA_ROOT"
EOT
{ cat "$BA_DIR/v54.toml"; printf '\n[land]\nv55 = true\n'; } > "$BA_DIR/v55.toml"
git -C "$BA_REPO" push -q origin refs/heads/zone/x:refs/backup/zone/x

git -C "$BA_REPO" checkout -q zone/x
echo behind > "$BA_REPO/file"
G -C "$BA_REPO" commit -qam behind
git -C "$BA_REPO" checkout -q develop
$CT branch-audit "$BA_DIR/v55.toml" > "$BA_DIR/behind.out" 2>&1; BA_RC=$?
check "backup audit behind: exit 0" "[ $BA_RC = 0 ]"
check "backup audit behind: heading and branch" "grep -Fxq 'backup behind, next push due: 1' '$BA_DIR/behind.out' && grep -Fxq '  zone/x' '$BA_DIR/behind.out'"
check "backup audit behind: no differs heading" "! grep -Fq 'allowed but GitHub differs' '$BA_DIR/behind.out'"
$CT patrol "$BA_DIR/v55.toml" --dry-run > "$BA_DIR/patrol.out" 2>&1; BA_RC=$?
check "backup audit behind patrol: succeeds with nothing to act on" "[ $BA_RC = 0 ] && grep -Fxq 'nothing to act on' '$BA_DIR/patrol.out'"
check "backup audit behind patrol: no BRANCHES or skipped audit" "! grep -Fq 'BRANCHES' '$BA_DIR/patrol.out' && ! grep -Fq 'skipped' '$BA_DIR/patrol.out'"

# Backup is "original"; the local tip is its amended rewrite, so the backup is no ancestor of it.
git -C "$BA_REPO" update-ref refs/heads/zone/x "$BA_BASE"
git -C "$BA_REPO" checkout -q zone/x
echo original > "$BA_REPO/file"
G -C "$BA_REPO" commit -qam original
git -C "$BA_REPO" push -q --force origin refs/heads/zone/x:refs/backup/zone/x
G -C "$BA_REPO" commit -q --amend -m rewritten
git -C "$BA_REPO" checkout -q develop
$CT branch-audit "$BA_DIR/v55.toml" > "$BA_DIR/diverged.out" 2>&1; BA_RC=$?
check "backup audit not ancestor: exit 1" "[ $BA_RC = 1 ]"
check "backup audit not ancestor: differs and branch" "grep -Fxq 'allowed but GitHub differs (or lacks it): 1' '$BA_DIR/diverged.out' && grep -Fxq '  zone/x' '$BA_DIR/diverged.out'"
check "backup audit not ancestor: no behind heading" "! grep -Fq 'backup behind' '$BA_DIR/diverged.out'"

# The backup holds a commit that only a second clone has: $BA_REPO lacks the object, so merge-base cannot show an ancestor.
git -C "$BA_REPO" update-ref refs/heads/zone/x "$BA_BASE"
git clone -q "$BA_ORIGIN" "$BA_DIR/other"
echo remote > "$BA_DIR/other/file"
G -C "$BA_DIR/other" commit -qam remote
git -C "$BA_DIR/other" push -q --force origin HEAD:refs/backup/zone/x
$CT branch-audit "$BA_DIR/v55.toml" > "$BA_DIR/unknown.out" 2>&1; BA_RC=$?
check "backup audit backup object not present locally: exit 1" "[ $BA_RC = 1 ]"
check "backup audit backup object not present locally: differs and branch" "grep -Fxq 'allowed but GitHub differs (or lacks it): 1' '$BA_DIR/unknown.out' && grep -Fxq '  zone/x' '$BA_DIR/unknown.out'"
check "backup audit backup object not present locally: no behind heading" "! grep -Fq 'backup behind' '$BA_DIR/unknown.out'"

git -C "$BA_REPO" push -q origin :refs/backup/zone/x
$CT branch-audit "$BA_DIR/v55.toml" > "$BA_DIR/missing.out" 2>&1; BA_RC=$?
check "backup audit missing: exit 1" "[ $BA_RC = 1 ]"
check "backup audit missing: differs and branch" "grep -Fxq 'allowed but GitHub differs (or lacks it): 1' '$BA_DIR/missing.out' && grep -Fxq '  zone/x' '$BA_DIR/missing.out'"
check "backup audit missing: no behind heading" "! grep -Fq 'backup behind' '$BA_DIR/missing.out'"

# Without [land] v55, zone/<lane> is not a kept name, so the local zone/x is a leftover.
$CT branch-audit "$BA_DIR/v54.toml" > "$BA_DIR/v54.out" 2>&1; BA_RC=$?
check "backup audit v5.4: exit 1" "[ $BA_RC = 1 ]"
check "backup audit v5.4: local branch not allowed" "grep -Fxq 'here, not allowed: 1' '$BA_DIR/v54.out' && grep -Fxq '  zone/x' '$BA_DIR/v54.out'"
check "backup audit v5.4: no behind heading" "! grep -Fq 'backup behind' '$BA_DIR/v54.out'"

# A backup whose local branch is gone is a GitHub leftover (Orc #5083).
git -C "$BA_REPO" branch -q -D zone/x
git -C "$BA_REPO" push -q origin "$BA_BASE:refs/backup/zone/x"
$CT branch-audit "$BA_DIR/v55.toml" > "$BA_DIR/gone.out" 2>&1; BA_RC=$?
check "backup audit branch gone here, backup on GitHub: exit 1" "[ $BA_RC = 1 ]"
check "backup audit branch gone here, backup on GitHub: whole output" "[ \"\$(cat '$BA_DIR/gone.out')\" = \"\$(printf '%s\n' 'branches: 1 here, 1 on GitHub; allowed by the rule: 1 here' 'on GitHub, not allowed: 1' '  refs/backup/zone/x')\" ]"

# The v5.5 sweep deletes landed orphan backups but preserves unlanded and non-sweep names.
git -C "$BA_REPO" branch worktree-agent-ob1 "$BA_BASE"
git -C "$BA_REPO" push -q origin refs/heads/worktree-agent-ob1:refs/backup/worktree-agent-ob1
git -C "$BA_REPO" branch -D worktree-agent-ob1 >/dev/null
git -C "$BA_REPO" checkout -q -b worktree-agent-ob2 "$BA_BASE"
echo unlanded > "$BA_REPO/file"
G -C "$BA_REPO" commit -qam unlanded
git -C "$BA_REPO" push -q origin refs/heads/worktree-agent-ob2:refs/backup/worktree-agent-ob2
git -C "$BA_REPO" checkout -q develop
git -C "$BA_REPO" branch -D worktree-agent-ob2 >/dev/null
$CT sweep-branches "$BA_DIR/v55.toml" > "$BA_DIR/sweep55.out" 2>&1
check "backup sweep v5.5 deletes landed orphan" "! git -C '$BA_ORIGIN' rev-parse -q --verify refs/backup/worktree-agent-ob1 >/dev/null"
check "backup sweep v5.5 keeps unlanded orphan" "git -C '$BA_ORIGIN' rev-parse -q --verify refs/backup/worktree-agent-ob2 >/dev/null"
check "backup sweep v5.5 keeps zone backup" "git -C '$BA_ORIGIN' rev-parse -q --verify refs/backup/zone/x >/dev/null"

git -C "$BA_REPO" push -q origin "$BA_BASE:refs/backup/worktree-agent-ob3"
$CT sweep-branches "$BA_DIR/v54.toml" > "$BA_DIR/sweep54.out" 2>&1
check "backup sweep v5.4 keeps landed orphan" "git -C '$BA_ORIGIN' rev-parse -q --verify refs/backup/worktree-agent-ob3 >/dev/null"

run_end
