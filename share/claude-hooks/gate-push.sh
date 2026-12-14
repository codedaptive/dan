#!/usr/bin/env bash
# PreToolUse/Bash hook — gates git push commands against safety
# checks: uncommitted files, last-commit author identity, and
# wormhole-running protection (no main-branch pushes on fulcrum
# or inclined while wormhole is running). Pass-through on any
# non-`git push` Bash command.
#
# Default mode: BLOCK. CLAUDE_HOOK_MODE=warn keeps the audit without denying.

set -euo pipefail

MODE="${CLAUDE_HOOK_MODE:-block}"
AUDIT_DIR="${HOME}/.claude/audit"
AUDIT_LOG="${AUDIT_DIR}/hook-events.log"
RAW_DIR="${AUDIT_DIR}/raw"
mkdir -p "$AUDIT_DIR" "$RAW_DIR"

ts="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"

stdin_raw="$(cat)"
echo "$stdin_raw" > "$RAW_DIR/preToolUse-Bash-${ts//[:T]/-}-$$.json"

# Parse the bash command; only act on git push
bash_command=""
if command -v jq >/dev/null 2>&1; then
    bash_command="$(printf '%s' "$stdin_raw" | jq -r '.tool_input.command // .input.command // ""' 2>/dev/null || printf '')"
fi

# Only gate git push commands; everything else passes through
case "$bash_command" in
    *"git push"*|*"git -C "*" push"*) ;;
    *)
        echo "${ts} | gate-push | mode=${MODE} | result=passthrough | reason=not_git_push" >> "$AUDIT_LOG"
        exit 0
        ;;
esac

if decision="$(printf '%s' "$bash_command" | /opt/homebrew/bin/python3 -c '
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(sys.argv[1])), "../../lib"))
from dan.program.hooks import session
from dan.hooks.gate_push import gate
gate(session(), sys.argv[2], sys.argv[3])
' "$0" "$ts" "$MODE" 2>/dev/null)"; then
    if [ -n "$decision" ]; then
        printf '%s\n' "$decision"
    fi
    exit 0
fi

# Claude treats exit 1 as permission. If Python cannot run, judge and audit
# here, including a quoted target directory, without another interpreter.
target_dir=.
dir_word="\"[^\"]+\"|'[^']+'|[^[:space:]]+"
git_target="git[[:space:]]+-C[[:space:]]+($dir_word)[^;&|]*[[:space:]]push"
cd_target="(^|&&|;)[[:space:]]*cd[[:space:]]+($dir_word)[[:space:]]*(&&|;)[^;|]*git[^;&|]*[[:space:]]push"
if [[ $bash_command =~ $git_target ]]; then
    target_dir=${BASH_REMATCH[1]}
elif [[ $bash_command =~ $cd_target ]]; then
    target_dir=${BASH_REMATCH[2]}
fi
target_dir="${target_dir#[\"\']}"
target_dir="${target_dir%[\"\']}"
case "$target_dir" in
    "~"|"~/"*) target_dir="$HOME${target_dir:1}" ;;
esac
repo_root=""
branch=""
if git -C "$target_dir" rev-parse --show-toplevel >/dev/null 2>&1; then
    repo_root="$(git -C "$target_dir" rev-parse --show-toplevel 2>/dev/null || printf '')"
    branch="$(git -C "$target_dir" rev-parse --abbrev-ref HEAD 2>/dev/null || printf '')"
fi
if [ -z "$repo_root" ]; then
    # Cannot tell which repo this push targets: stand aside rather than block on a guess.
    echo "${ts} | gate-push | mode=${MODE} | result=passthrough | reason=target_unknown | dir=${target_dir}" >> "$AUDIT_LOG"
    exit 0
fi

# Untracked scratch files never travel with a push.
dirty=0
if [ -n "$(git -C "$repo_root" status --porcelain --untracked-files=no 2>/dev/null || true)" ]; then
    dirty=1
fi
last_author_email="$(git -C "$repo_root" log -1 --format='%ae' 2>/dev/null || printf '')"

# Wormhole running on a product repository’s main branch
# Per Joe's tool knowledge: ps aux | grep | grep -v grep is more
# reliable than pgrep for capital-P Python processes
wormhole_running=0
if ps aux 2>/dev/null | grep -i "micro-wormhole\|micro_wormhole" | grep -v grep >/dev/null 2>&1; then
    wormhole_running=1
fi
in_fulcrum_or_inclined=0
case "$repo_root" in
    */fulcrum|*/inclined) in_fulcrum_or_inclined=1 ;;
esac

# Compose violations list
violations=""
if [ "$dirty" = "1" ]; then
    violations="${violations}uncommitted_files; "
fi
if [ -z "$last_author_email" ] || \
   ! printf '%s' "$last_author_email" | grep -E "(skippy|bilby|smythe|adams|nagatha|simms|kong)@" >/dev/null 2>&1; then
    violations="${violations}unrecognized_commit_author=${last_author_email}; "
fi
if [ "$wormhole_running" = "1" ] && [ "$in_fulcrum_or_inclined" = "1" ] && [ "$branch" = "main" ]; then
    violations="${violations}wormhole_running_main_push_to_product_repo; "
fi

if [ -z "$violations" ]; then
    echo "${ts} | gate-push | mode=${MODE} | result=allow | repo=${repo_root} | branch=${branch}" >> "$AUDIT_LOG"
    exit 0
fi

# Violations present
if [ "$MODE" = "block" ]; then
    echo "${ts} | gate-push | mode=${MODE} | result=block | repo=${repo_root} | branch=${branch} | violations=${violations}" >> "$AUDIT_LOG"
    cat <<JSON
{"permissionDecision": "deny", "reason": "git push to ${repo_root} (branch ${branch}) blocked. Violations: ${violations}If push is intentional and the violations are expected, set CLAUDE_HOOK_MODE=warn for this session OR fix the violations and retry."}
JSON
    exit 0
else
    echo "${ts} | gate-push | mode=${MODE} | result=warn | repo=${repo_root} | branch=${branch} | violations=${violations}" >> "$AUDIT_LOG"
    exit 0
fi
