#!/bin/bash
# A compact start restores the charter to the orchestrator and designer only.
# Other starts and seats do not receive it; absent or unreadable charters are silent.
# Each row runs this worktree's start hook with a scratch manifest and HOME.
root="$(cd "$(dirname "$0")/../.." && pwd)"
G="$root/share/claude-hooks/zone-guard.py"
tmp="${TMPDIR:-/tmp}"
T="$(mktemp -d "${tmp%/}/zone-guard-brief-charter.XXXXXX")" || exit 1
trap 'rm -rf "$T"' EXIT
for v in $(compgen -e); do case "$v" in CODETEAM_*|CT_*) unset "$v";; esac; done
mkdir -p "$T/userhome" "$T/codeteam-home" "$T/team/team" \
  "$T/team/workcrews/Widget/repo-Widget/packages/Widget" \
  "$T/team/workcrews/Widget/ledger/memory"
export HOME="$T/userhome"
export GIT_CEILING_DIRECTORIES="$T"
export CODETEAM_BIN=/usr/bin/true
export CODETEAM_HOME="$T/codeteam-home"
export PYTHONDONTWRITEBYTECODE=1
printf '%s\n' '{"lanes": {"Widget": {"path": "packages/Widget"}}}' > "$T/team/team/team.json"
marker="Charter marker 4c1d: the product's purpose."
printf '%s\n' "$marker" > "$T/charter"
printf '%s\n' "$marker" > "$T/unreadable"
chmod 000 "$T/unreadable"

for variant in present unset empty missing unreadable; do
  case "$variant" in
    present) printf 'charter = "%s"\n' "$T/charter" ;;
    unset) : ;;
    empty) printf 'charter = ""\n' ;;
    missing) printf 'charter = "%s"\n' "$T/missing" ;;
    unreadable) printf 'charter = "%s"\n' "$T/unreadable" ;;
  esac > "$T/$variant.toml"
  cat >> "$T/$variant.toml" <<'EOF'
[[assistants]]
name = "Designer"
role = "designer"

[[assistants]]
name = "Kong"
EOF
done

PASS=0; FAIL=0
row() {
  local source="$1" seat="$2" variant="$3" expected="$4" rc=0 ok=1
  (
    export CODETEAM_MANIFEST="$T/$variant.toml" CODETEAM_SESSION="$seat"
    unset CODETEAM_SWT CODETEAM_ZONE
    if [ "$seat" = Widget ]; then
      export CODETEAM_SWT="$T/team/workcrews/Widget/repo-Widget" CODETEAM_ZONE=packages/Widget
    fi
    printf '{"source":"%s"}' "$source" | /opt/homebrew/bin/python3 "$G" start
  ) > "$T/output" || rc=$?
  if [ "$rc" -eq 0 ]; then
    case "$expected" in
      show) grep -qF -- "$marker" "$T/output" && ok=0 ;;
      absent) grep -qF -- "$marker" "$T/output" || ok=0 ;;
      empty) [ ! -s "$T/output" ] && ok=0 ;;
    esac
  fi
  if [ "$ok" -eq 0 ]; then
    PASS=$((PASS+1)); echo "  PASS $source $seat $variant: $expected"
  else
    FAIL=$((FAIL+1)); echo "  FAIL $source $seat $variant: $expected (exit $rc)"
  fi
}

while read -r source seat variant expected; do
  row "$source" "$seat" "$variant" "$expected"
done <<'EOF'
compact orc present show
compact Designer present show
startup orc present absent
resume orc present absent
clear orc present absent
startup Designer present absent
resume Designer present absent
clear Designer present absent
compact Kong present absent
compact Widget present absent
compact orc unset empty
compact orc empty empty
compact orc missing empty
compact orc unreadable empty
EOF

if grep -q error_fail_open "$T/userhome/.claude/audit/hook-events.log" 2>/dev/null; then
  FAIL=$((FAIL+1)); echo '  FAIL audit: no error_fail_open'
else
  PASS=$((PASS+1)); echo '  PASS audit: no error_fail_open'
fi
echo "== zone-guard-brief-charter: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
