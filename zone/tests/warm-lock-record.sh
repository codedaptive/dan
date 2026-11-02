#!/bin/bash
# zone/tests/warm-lock-record.sh: share/claude-hooks/worktree-create.py writes the holder record (S-15) into
# <git dir of the new worktree>/codeteam-warm.lock once its detached warm has started.
# 1. A warm in a team-* lane writes one JSON line: tool "warm", the worktree the hook printed, team "team-x",
#    session "s1" from CODETEAM_SESSION, since in epoch seconds, and pid = the warm wrapper's (the parent of
#    its make, alive while the warm runs).
# 2. CODETEAM_SESSION unset, or empty: session null.
# 3. A failed write (os.ftruncate and os.pwrite raise OSError) is swallowed: the hook exits 0, prints the
#    worktree, and the warm still runs to "warm ended: 0".
# 4. CODETEAM_WARM unset: no warm and no record; the hook exits 0 and prints the worktree.
# The scratch lane's Makefile is the stub `warm` target: it sleeps 1 s, then writes its make's parent pid to
# a probe file, so nothing real builds. MAKEFILES and MAKEFLAGS are unset: sessions point them at the live
# checkout. Checks 3 and 4 pass on the code before the change, which writes no record yet.
set -u
here="$(cd "$(dirname "$0")/../.." && pwd)"
hook="$here/share/claude-hooks/worktree-create.py"
tmp="$(cd "$(mktemp -d)" && pwd -P)"
trap 'rm -rf "$tmp"' EXIT
unset MAKEFILES MAKEFLAGS CODETEAM_ZONE MOOT_SWIFT_XCODE
export HOME="$tmp/home" XDG_CONFIG_HOME="$tmp/home/.config" PROBE="$tmp/probe"
export GIT_AUTHOR_NAME=frey GIT_AUTHOR_EMAIL=frey@example.invalid
export GIT_COMMITTER_NAME=frey GIT_COMMITTER_EMAIL=frey@example.invalid
fail=0

# field FILE KEY: the record's value for KEY as JSON; <missing> or <unreadable> when there is none.
field() {
  python3 -I -c 'import json, sys
print(json.dumps(json.load(open(sys.argv[1])).get(sys.argv[2], "<missing>")))' "$1" "$2" 2>/dev/null || echo "<unreadable>"
}

# record_keys FILE: the record's keys, sorted, as JSON.
record_keys() {
  python3 -I -c 'import json, sys
print(json.dumps(sorted(json.load(open(sys.argv[1])))))' "$1" 2>/dev/null || echo "<unreadable>"
}

# lines_of FILE: the number of newlines in FILE (empty when FILE is absent).
lines_of() { { wc -l < "$1"; } 2>/dev/null | tr -d ' '; }

# gitdir_of WORKTREE: the worktree's absolute git dir (empty when the folder is not there).
gitdir_of() { [ -d "$1" ] && git -C "$1" rev-parse --path-format=absolute --git-dir; }

# warm_end LOG: wait up to 30 s for the warm's "warm ended" line, then print the log's last line.
warm_end() {
  local i=0
  until grep -q '^warm ended' "$1" 2>/dev/null; do
    i=$((i + 1))
    [ "$i" -gt 300 ] && break
    sleep 0.1
  done
  tail -n 1 "$1" 2>/dev/null
}

# expect LABEL GOT WANT: one ok or FAIL line.
expect() {
  if [ "$2" = "$3" ]; then echo "ok   $1"
  else echo "FAIL $1: got [$2], want [$3]"; fail=1; fi
}

# hook_in NAME: the hook's stdin for a new worktree NAME in the scratch lane.
hook_in() { printf '{"name":"%s","cwd":"%s"}' "$1" "$lane"; }

lane="$HOME/devlop/team-x/workcrews/zone/lane"
mkdir -p "$PROBE" "$lane"
printf 'warm:\n\t@sleep 1\n\t@ps -o ppid= -p $$PPID | tr -d " " > "$$PROBE/$(notdir $(CURDIR))"\n' > "$lane/Makefile"
git -C "$lane" init -q && git -C "$lane" add Makefile && git -C "$lane" commit -q -m scratch \
  || { echo "FAIL setup: scratch lane repo"; exit 1; }

hook_in w1 | env CODETEAM_WARM=1 CODETEAM_SESSION=s1 "$hook" > "$tmp/out1" 2> "$tmp/err1"; rc1=$?
dest1="$(cat "$tmp/out1")"
lock1="$(gitdir_of "$dest1")/codeteam-warm.lock"
log1="$(dirname "$dest1")/warm-w1.log"
now="$(date +%s)"
pid1="$(field "$lock1" pid)"
alive1="$(kill -0 "$pid1" 2>/dev/null && echo yes)"

hook_in w2 | env -u CODETEAM_SESSION CODETEAM_WARM=1 "$hook" > "$tmp/out2" 2> "$tmp/err2"; rc2=$?
hook_in w3 | env CODETEAM_SESSION= CODETEAM_WARM=1 "$hook" > "$tmp/out3" 2> "$tmp/err3"; rc3=$?

mkdir -p "$tmp/sc"
# Refuses every record write and says so on stderr, which shows the write was attempted and the stub loaded.
printf '%s\n' 'import os, sys' 'def refuse(*args, **kwargs):' \
  '    sys.stderr.write("warm-lock test: write refused\n")' '    raise OSError(30, "read-only (test)")' \
  'os.ftruncate = refuse' 'os.pwrite = refuse' > "$tmp/sc/sitecustomize.py"
hook_in w4 | env PYTHONPATH="$tmp/sc" CODETEAM_WARM=1 CODETEAM_SESSION=s1 "$hook" > "$tmp/out4" 2> "$tmp/err4"; rc4=$?

hook_in w5 | env -u CODETEAM_WARM CODETEAM_SESSION=s1 "$hook" > "$tmp/out5" 2> "$tmp/err5"; rc5=$?

# Check 1: the record of the warm the hook started.
expect "check 1: hook exits 0" "$rc1" 0
expect "check 1: hook prints the worktree" "$([ -d "$dest1" ] && echo yes)" yes
expect "check 1: the record is one JSON line" "$(lines_of "$lock1")" 1
expect "check 1: record keys" "$(record_keys "$lock1")" '["pid", "session", "since", "team", "tool", "worktree"]'
expect "check 1: tool is warm" "$(field "$lock1" tool)" '"warm"'
expect "check 1: worktree is the path the hook printed" "$(field "$lock1" worktree)" "\"$dest1\""
expect "check 1: team is the team-* folder" "$(field "$lock1" team)" '"team-x"'
expect "check 1: session is CODETEAM_SESSION" "$(field "$lock1" session)" '"s1"'
expect "check 1: pid is alive while the warm runs" "$alive1" yes
since1="$(field "$lock1" since)"
case "$since1" in
  ''|*[!0-9]*) since_ok=no ;;
  *) d=$((now - since1)); [ "$d" -ge -5 ] && [ "$d" -le 60 ] && since_ok=yes || since_ok=no ;;
esac
expect "check 1: since is epoch seconds, about now" "$since_ok" yes
expect "check 1: warm ended 0" "$(warm_end "$log1")" "warm ended: 0"
expect "check 1: pid is the warm wrapper, the parent of its make" "$pid1" "$(cat "$PROBE/w1" 2>/dev/null)"

# Check 2: session is null when CODETEAM_SESSION is unset or empty.
dest2="$(cat "$tmp/out2")"
lock2="$(gitdir_of "$dest2")/codeteam-warm.lock"
expect "check 2: hook exits 0 without CODETEAM_SESSION" "$rc2" 0
expect "check 2: session null when CODETEAM_SESSION is unset" "$(field "$lock2" session)" null
dest3="$(cat "$tmp/out3")"
lock3="$(gitdir_of "$dest3")/codeteam-warm.lock"
expect "check 2: session null when CODETEAM_SESSION is empty" "$(field "$lock3" session)" null
expect "check 2: warm w2 ended 0" "$(warm_end "$(dirname "$dest2")/warm-w2.log")" "warm ended: 0"
expect "check 2: warm w3 ended 0" "$(warm_end "$(dirname "$dest3")/warm-w3.log")" "warm ended: 0"

# Check 3: a failed record write is swallowed; the hook and the warm go on.
expect "check 3: hook exits 0 when the record write fails" "$rc4" 0
dest4="$(cat "$tmp/out4")"
expect "check 3: hook still prints the worktree" "$([ -d "$dest4" ] && echo yes)" yes
expect "check 3: the refused write was attempted (stub marker on the hook's stderr)" "$(grep -q 'write refused' "$tmp/err4" && echo yes)" yes
lock4="$(gitdir_of "$dest4")/codeteam-warm.lock"
expect "check 3: the lock holds no valid record (empty or not JSON)" "$(field "$lock4" tool)" "<unreadable>"
expect "check 3: warm still runs to ended 0" "$(warm_end "$(dirname "$dest4")/warm-w4.log")" "warm ended: 0"

# Check 4: without CODETEAM_WARM there is no warm and no record.
expect "check 4: hook exits 0 without CODETEAM_WARM" "$rc5" 0
dest5="$(cat "$tmp/out5")"
expect "check 4: hook prints the worktree" "$([ -d "$dest5" ] && echo yes)" yes
expect "check 4: no lock record" "$([ -s "$(gitdir_of "$dest5")/codeteam-warm.lock" ] && echo written || echo none)" none
expect "check 4: no warm log" "$([ -e "$(dirname "$dest5")/warm-w5.log" ] && echo started || echo none)" none

exit $fail
