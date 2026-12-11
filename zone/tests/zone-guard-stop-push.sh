#!/bin/bash
# zone/tests/zone-guard-stop-push.sh: the zone guard's stop hook (zone_guard/mode_stop.py, step 2)
# counts a turn as pushed only when a Bash command RUNS a push (REQUEST #939, stop-push-match). Before
# the change it matched the words `git push`, `push-up` and `zone-tool ledger close` anywhere in a
# command, so a say line, a ledger row, a commit message, an echo, a grep or a heredoc that names
# push-up sent the turn back to file a moot note (five false stops). Rows: the commands that only name
# a push must not block; the commands that run one (codeteam push-up by any path, codeteam2 push-up,
# git push with and without -C or -c, zone-tool ledger close, bash -c, eval, env, VAR=, sudo,
# doas and nice prefixes,
# segments after then or do) must block when no moot note follows; a push followed by
# moot_file_memory must not block. After a push, Write, Edit or MultiEdit to the pending moot file also counts;
# another file, a Bash command naming it, or a Write before the push does not. A block names the
# pending file's absolute path. Each row runs `zone-guard.py stop` on a JSONL transcript under
# $TMPDIR (removed on exit). Nothing reaches the live ledger, a team or the real audit log: HOME is
# scratch, CODETEAM_BIN is /usr/bin/true, and the lane is scratch. A guard exit or error_fail_open fails.
# One guard run per row. No sleeps, no network.
root="$(cd "$(dirname "$0")/../.." && pwd)"
G="$root/share/claude-hooks/zone-guard.py"
tmp="${TMPDIR:-/tmp}"   # no trailing slash, so the path the guard prints matches $PENDING's string
T="$(mktemp -d "${tmp%/}/zone-guard-stop-push.XXXXXX")"
trap 'rm -rf "$T"' EXIT
# Same result from a lane session as from a plain shell: clear every CODETEAM_* and CT_* the caller
# exported, then set a scratch lane (zone-guard-orc-owns.sh does the same).
for v in $(compgen -e); do case "$v" in CODETEAM_*|CT_*) unset "$v";; esac; done
mkdir -p "$T/rows" "$T/home" "$T/lane/repo"
export CODETEAM_SESSION=zone-test CODETEAM_SWT="$T/lane/repo" CODETEAM_BIN=/usr/bin/true \
  CODETEAM_MANIFEST="$T/none.toml"
PASS=0; FAIL=0; NROW=0

# mk FILE COMMAND MOOT(yes|no): a transcript with a user prompt, one Bash tool_use running COMMAND,
# and a moot_file_memory tool_use after it when MOOT is yes.
mk() {
  /opt/homebrew/bin/python3 -c '
import json, sys
path, cmd, moot = sys.argv[1], sys.argv[2], sys.argv[3] == "yes"
rows = [{"type": "user", "message": {"content": "go"}},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": cmd}}]}}]
if moot:
    rows.append({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "mcp__plugin_mootx01_memory__moot_file_memory", "input": {"content": "note"}}]}})
with open(path, "w") as f:
    f.write("".join(json.dumps(r) + "\n" for r in rows))
' "$1" "$2" "$3"
}

# mk_tools FILE TOOL ARG ORDER: a push and a file tool (or Bash command) in the requested order.
mk_tools() {
  /opt/homebrew/bin/python3 -c '
import json, sys
path, name, arg, order = sys.argv[1:]
push = {"type": "tool_use", "name": "Bash", "input": {"command": "git push origin lane/zone"}}
inputs = {"Write": {"file_path": arg, "content": "pair"},
          "Edit": {"file_path": arg, "old_string": "old", "new_string": "pair"},
          "MultiEdit": {"file_path": arg, "edits": [{"old_string": "old", "new_string": "pair"}]},
          "Bash": {"command": arg}}
tool = {"type": "tool_use", "name": name, "input": inputs[name]}
tools = [tool, push] if order == "before" else [push, tool]
rows = [{"type": "user", "message": {"content": "go"}}]
rows.extend({"type": "assistant", "message": {"content": [t]}} for t in tools)
with open(path, "w") as f:
    f.write("".join(json.dumps(r) + "\n" for r in rows))
' "$1" "$2" "$3" "$4"
}

# check block|pass LABEL COMMAND [MOOT [TOOL ARG ORDER [REASON_PATH]]].
check() {
  want="$1"; label="$2"; cmd="$3"; moot="${4:-no}"
  NROW=$((NROW + 1)); tr="$T/rows/$NROW.jsonl"
  if [ -n "${5:-}" ]; then
    mk_tools "$tr" "$5" "$6" "$7"
  else
    mk "$tr" "$cmd" "$moot"
  fi
  rm -f "$T/home/.claude/audit/hook-events.log"
  out=$(printf '{"transcript_path": "%s"}' "$tr" | HOME="$T/home" /opt/homebrew/bin/python3 "$G" stop 2>/dev/null)
  rc=$?
  if [ "$rc" -ne 0 ] || grep -q error_fail_open "$T/home/.claude/audit/hook-events.log" 2>/dev/null; then
    FAIL=$((FAIL + 1)); echo "  FAIL $label (the guard errored, exit $rc)"; return
  fi
  case "$out" in *'"decision": "block"'*) got=block;; *) got=pass;; esac
  if [ "$got" != "$want" ]; then
    FAIL=$((FAIL + 1)); echo "  FAIL $label (stop $got, wanted $want)"
  elif [ -n "${8:-}" ] && ! printf '%s' "$out" | /opt/homebrew/bin/python3 -c 'import json, sys; sys.exit(0 if sys.argv[1] in json.load(sys.stdin).get("reason", "") else 1)' "$8"; then
    FAIL=$((FAIL + 1)); echo "  FAIL $label (block reason lacks pending path)"
  else
    PASS=$((PASS + 1)); echo "  PASS $label"
  fi
}

heredoc="cat > /tmp/x <<'EOF'
git push origin main
codeteam push-up m z
EOF"

# False positives: a command that only names a push. None of these may block.
check pass "say line naming push-up-orc-owns does not block" \
  'codeteam say teams/x.toml zone codeteam NOTE zone "push-up-orc-owns landed"'
check pass "zone-tool ledger add of a feature named push-up-x does not block" \
  'bin/zone-tool ledger add push-up-x "row"'
check pass "zone-tool ledger stage of push-up-x does not block" \
  'bin/zone-tool ledger stage push-up-x'
check pass "git commit whose -m names push-up does not block" \
  'git commit -m "fix push-up check"'
check pass "echo of git push does not block" \
  'echo "git push"'
check pass "grep for push-up does not block" \
  'grep -n push-up ledger/issues.md'
check pass "heredoc body naming git push and codeteam push-up does not block" "$heredoc"
check pass "rg for git push or push-up does not block" \
  "rg 'git push|push-up' share"

# True positives: a command that runs a push or a close, with no moot note after it. All must block.
check block "codeteam push-up blocks" \
  'codeteam push-up teams/codeteam.toml zone -f feat -m "msg"'
check block "codeteam push-up by full path blocks" \
  '/Users/bob/devlop/codeteam/bin/codeteam push-up teams/codeteam.toml zone -f feat -m msg'
check block "codeteam2 push-up blocks" \
  'v2/bin/codeteam2 push-up teams/codeteam.toml zone -f feat -m msg'
check block "git push blocks" \
  'git push origin lane/zone'
check block "substitution-dollar git push blocks" \
  'echo $(git push)'
deep_push='git push'
for ((i = 0; i < 600; i++)); do deep_push='echo $('"$deep_push"')'; done
check block "deep quoted substitution git push blocks" "echo \"\$($deep_push)\""
check block "substitution-backtick git push blocks" \
  'echo `git push`'
check block "git -C dir push blocks" \
  'git -C /tmp/repo push'
check block "zone-tool ledger close blocks" \
  'bin/zone-tool ledger close feat'
check block "git push after cd and && blocks" \
  'cd /tmp && git push'
check block "python3 bin/codeteam push-up blocks" \
  'python3 bin/codeteam push-up m z -f f -m x'
check block "bash -c with git push blocks" \
  'bash -c "git push origin x"'

# Contract forms the row list above does not name: git -c k=v before push, eval, env, VAR=, sudo, doas and
# nice prefixes, and a segment after then or do.
check block "git -c k=v push blocks" \
  'git -c user.name=x push origin main'
check block "eval of git push blocks" \
  'eval "git push origin x"'
check block "env prefix before git push blocks" \
  'env GIT_TERMINAL_PROMPT=0 git push origin x'
check block "VAR= prefix before git push blocks" \
  'FOO=1 git push origin x'
check block "git push after then blocks" \
  'if true; then git push origin x; fi'
check block "git push after do blocks" \
  'for i in 1; do git push origin x; done'
check block "sudo git push blocks" \
  'sudo git push origin x'
check block "nice git push blocks" \
  'nice git push origin x'
check block "sudo user with end of options git push blocks" \
  'sudo -u bob -- git push origin x'
check block "doas git push blocks" \
  'doas git push origin x'
check block "nice adjustment git push blocks" \
  'nice --adjustment 5 git push origin x'
check block "sudo shell git push blocks" \
  'sudo -s git push origin x'
check block "sudo shell bash script git push blocks" \
  "sudo -s bash -c 'git push origin x'"

# A push followed by a moot note: the turn is not sent back.
check pass "git push followed by moot_file_memory does not block" \
  'git push origin lane/zone' yes

# Parking after a push counts only for a file tool on this lane's pending moot file.
PENDING="$T/lane/ledger/memory/pending-moot.md"
check pass "push then Write to pending moot does not block" '' no Write "$PENDING" after
check pass "push then Edit to pending moot does not block" '' no Edit "$PENDING" after
check pass "push then MultiEdit to pending moot does not block" '' no MultiEdit "$PENDING" after
cat_pending="cat >> '$PENDING' <<'EOF'
pair
EOF"
check block "push then Bash naming pending moot blocks" '' no Bash "$cat_pending" after
check block "Write to pending moot before push blocks" '' no Write "$PENDING" before
check block "block reason names absolute pending moot path" '' no Write "$T/lane/ledger/other.md" after "$PENDING"

echo "== zone-guard-stop-push: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
