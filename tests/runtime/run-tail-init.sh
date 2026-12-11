#!/bin/bash
# codeteam's init on a plain git checkout, and init's refusal of unowned packages: cases that need no team, run apart
# from tests/run.sh. It sets up through tests/runtime/run-setup.sh (its own scratchpad/tests-$$), and
# CODETEAM_RIT_SELECTOR picks among its cases as it does on run.sh.
source "$(cd "$(dirname "$0")" && pwd)/run-setup.sh"

# --- init on a plain git checkout: [land] v55 without enabled, and the detached-checkout refusal, inside this test's scratch folder.
IT="$T/init-git"; IR="$IT/repo"
mkdir -p "$IR/crates/a"
git init -q -b main "$IR"
echo a > "$IR/crates/a/file"
git -C "$IR" add .; G -C "$IR" commit -qm initial
git init -q --bare "$IT/origin.git"
git -C "$IR" remote add origin "$IT/origin.git"
# [land] v55 without enabled cuts from integration (S-42).
cat > "$IT/noenabled-team.toml" <<EOT
product = "v55test"
repo = "$IR"
base = "main"
worktree_root = "$IT/noenabled-root"
[[lanes]]
name = "a"
path = "crates/a"
[land]
v55 = true
EOT
IT_INTEGRATION_SHA=$(G -C "$IR" commit-tree 'main^{tree}' -p main -m 'advance integration')
git -C "$IR" branch -f integration "$IT_INTEGRATION_SHA"
$CTI init "$IT/noenabled-team.toml" --lanes a > "$IT/noenabled.out" 2>&1; IT_NOENABLED_RC=$?
IT_NOENABLED_WT=$(git -C "$IR" worktree list --porcelain | awk '/^worktree / {path = substr($0, 10)} /^branch refs\/heads\/lane\/a$/ {print path}')
check "init without enabled: succeeds" "[ $IT_NOENABLED_RC = 0 ]"
check "init without enabled: lane starts at integration" "[ -n '$IT_NOENABLED_WT' ] && [ \"\$(git -C '$IT_NOENABLED_WT' rev-parse HEAD)\" = \"\$(git -C '$IR' rev-parse refs/heads/integration)\" ]"
$CTI status "$IT/noenabled-team.toml" > "$IT/noenabled-status.out" 2>&1; IT_NOENABLED_STATUS_RC=$?
check "init without enabled: status reports only integration" "[ $IT_NOENABLED_STATUS_RC = 0 ] && grep -Fxq 'v55test: integration is 1 ahead of main' '$IT/noenabled-status.out' && ! grep -Fq 'exchange is' '$IT/noenabled-status.out'"
cat > "$IT/git-team.toml" <<EOT
product = "gittest"
repo = "$IR"
base = "main"
worktree_root = "$IT/git-root"
[[lanes]]
name = "a"
path = "crates/a"
EOT
git -C "$IR" checkout -q --detach main
$CTI init "$IT/git-team.toml" --lanes a > "$IT/git.out" 2>&1; IT_GIT_RC=$?
check "git init: detached checkout keeps the existing refusal" "[ $IT_GIT_RC != 0 ] && grep -Fq 'must be the checkout of main' '$IT/git.out'"
IT_DETACHED_REPO="$IT/detached-repo"
mkdir -p "$IT_DETACHED_REPO/crates/a"
git init -q -b main "$IT_DETACHED_REPO"
echo a > "$IT_DETACHED_REPO/crates/a/file"
git -C "$IT_DETACHED_REPO" add .; G -C "$IT_DETACHED_REPO" commit -qm initial
git -C "$IT_DETACHED_REPO" checkout -q --detach main
cat > "$IT/detached-v55-team.toml" <<EOT
product = "detachedv55test"
repo = "$IT_DETACHED_REPO"
base = "main"
worktree_root = "$IT/detached-v55-root"
[[lanes]]
name = "a"
path = "crates/a"
[land]
v55 = true
EOT
$CTI init "$IT/detached-v55-team.toml" --lanes a > "$IT/detached-v55.out" 2>&1; IT_DETACHED_V55_RC=$?
check "v55 detached init: checkout detached at base passes" "[ $IT_DETACHED_V55_RC = 0 ]"

# Init must reject unowned code before writing state, including on a dry run.
init_package_case() {
  local d="$T/init-packages" repo="$T/init-packages/repo" root="$T/init-packages/team-root" rc dry_rc good_rc result=0
  mkdir -p "$repo/crates/cli" "$repo/docs"
  git init -q -b main "$repo"
  echo package > "$repo/crates/cli/Cargo.toml"; echo docs > "$repo/docs/x"
  git -C "$repo" add .; G -C "$repo" commit -qm initial
  cat > "$d/team.toml" <<EOT
product = "packagetest"
repo = "$repo"
base = "main"
worktree_root = "$root"
[[lanes]]
name = "docs"
path = "docs"
EOT
  $CTI init "$d/team.toml" --lanes docs > "$d/init.out" 2>&1; rc=$?
  [ "$rc" != 0 ] && grep -Fq 'crates/cli has no lane; its code would fall to the orc zone' "$d/init.out" || result=1
  [ ! -e "$root/team/team.json" ] && [ "$(git -C "$repo" worktree list --porcelain | grep -c '^worktree ')" = 1 ] || result=1
  $CTI init "$d/team.toml" --lanes docs --dry-run > "$d/dry.out" 2>&1; dry_rc=$?
  [ "$dry_rc" != 0 ] && grep -Fq 'crates/cli has no lane; its code would fall to the orc zone' "$d/dry.out" || result=1
  [ ! -e "$root/team/team.json" ] && [ "$(git -C "$repo" worktree list --porcelain | grep -c '^worktree ')" = 1 ] || result=1
  cat >> "$d/team.toml" <<EOT
[[lanes]]
name = "cli"
path = "crates/cli"
EOT
  $CTI init "$d/team.toml" --lanes docs --dry-run > "$d/covered.out" 2>&1; good_rc=$?
  [ "$good_rc" = 0 ] || result=1
  [ "$result" = 0 ]
}
check "init rejects unowned packages before writing and accepts owned packages" "init_package_case"

run_end
