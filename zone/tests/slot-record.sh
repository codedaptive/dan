#!/bin/bash
# zone/tests/slot-record.sh: bin/codeteam-slot writes the holder record (team/settled.md S-15)
# into the compile slot it takes, before it execs the wrapped tool. The write is best effort:
# a record that cannot be made or written never stops the tool, which runs with the same exit.
#  1. A gated `cargo build` from a team-x worktree writes one JSON line: team "team-x", session
#     "s1", worktree (git's top level), tool "cargo", pid (the tool's pid), since (now). Exit 7.
#  2. CODETEAM_SESSION unset: session null.
#  3. A gated build from a folder outside any git repo: worktree and team null. Exit 7.
#  4. A git that exits 1 on PATH: worktree and team null. Exit 7.
#  5. The slot write refused (os.ftruncate and os.pwrite raise): the write is attempted and
#     refused, and the tool still runs with its output and exit 7.
#  6. An ungated `cargo --version`: the slot file keeps its sentinel line. Exit 7.
#  7. CODETEAM_SLOT_HELD=1 on a gated build: the slot file keeps its sentinel line. Exit 7.
# Checks 1 to 5 are red on the code before the change: no record, and no write attempt. Checks 6
# and 7 pass before the change; they guard that a call which takes no slot never overwrites the
# record of the holder.
set -u
here="$(cd "$(dirname "$0")/../.." && pwd)"
slot="$here/bin/codeteam-slot"
py=/opt/homebrew/bin/python3
tmp="$(cd "$(mktemp -d)" && pwd -P)"
trap 'rm -rf "$tmp"' EXIT
path="$tmp/stub:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
fail=0
ok()  { echo "ok   $1"; }
bad() { echo "FAIL $1: $2"; fail=1; }

proj="$tmp/team-x/proj"
plain="$tmp/team-x/plain"
mkdir -p "$proj" "$plain" "$tmp/stub" "$tmp/gitstub" "$tmp/sc"
git -C "$proj" init -q
# The tool stand-in: prints its pid, then the slot file as it stands while the tool runs.
printf '#!/bin/sh\necho "pid=$$"\ncat "$CODETEAM_SLOT_DIR/slot0"\nexit 7\n' > "$tmp/stub/cargo"
printf '#!/bin/sh\nexit 1\n' > "$tmp/gitstub/git"
# Refuses every slot write and says so on stderr, which shows the write was attempted.
printf '%s\n' 'import os, sys' 'def refuse(*args, **kwargs):' \
  '    sys.stderr.write("slot-record test: write refused\n")' '    raise OSError(30, "read-only (test)")' \
  'os.ftruncate = refuse' 'os.pwrite = refuse' > "$tmp/sc/sitecustomize.py"
chmod +x "$tmp/stub/cargo" "$tmp/gitstub/git"

# holder_record <stdout file> [key=value ...]: the file is the tool's stdout, "pid=N" and then
# the slot file's contents as the tool saw them. That must be exactly one JSON line whose pid is
# the tool's and whose since is now. Each key=value must match its field (null is JSON null).
holder_record() {
  "$py" -I -c '
import json, sys, time
head, _, body = open(sys.argv[1], encoding="utf-8").read().partition("\n")
if not (head.startswith("pid=") and head[4:].isdigit()):
    sys.exit("the tool did not run: first line is " + repr(head))
if body.count("\n") != 1 or not body.endswith("\n"):
    sys.exit("the slot file is not one JSON line: " + repr(body))
rec = json.loads(body)
if sorted(rec) != ["pid", "session", "since", "team", "tool", "worktree"]:
    sys.exit("fields are " + ", ".join(sorted(rec)))
if rec["pid"] != int(head[4:]):
    sys.exit("pid is %r, the tool is %s" % (rec["pid"], head[4:]))
if type(rec["since"]) is not int or abs(time.time() - rec["since"]) > 60:
    sys.exit("since is %r, not now" % (rec["since"],))
for pair in sys.argv[2:]:
    key, _, want = pair.partition("=")
    want = None if want == "null" else want
    if rec[key] != want:
        sys.exit("%s is %r, want %r" % (key, rec[key], want))
' "$@" 2>&1
}

# 1. A gated build from a team-x worktree.
(cd "$proj" && env -i PATH="$path" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_COMPILE_SLOTS=1 \
  CODETEAM_SLOT_DIR="$tmp/c1" CODETEAM_SESSION=s1 "$slot" cargo build >"$tmp/c1.out" 2>"$tmp/c1.err")
rc=$?
if v="$(holder_record "$tmp/c1.out" team=team-x session=s1 worktree="$proj" tool=cargo)" && [ "$rc" = 7 ]; then
  ok "gated cargo build writes the holder record and exits 7"
else bad "gated cargo build writes the holder record" "${v:-exit $rc, want 7}"; fi

# 2. CODETEAM_SESSION unset.
(cd "$proj" && env -i PATH="$path" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_COMPILE_SLOTS=1 \
  CODETEAM_SLOT_DIR="$tmp/c2" "$slot" cargo build >"$tmp/c2.out" 2>"$tmp/c2.err")
rc=$?
if v="$(holder_record "$tmp/c2.out" team=team-x session=null worktree="$proj" tool=cargo)" && [ "$rc" = 7 ]; then
  ok "CODETEAM_SESSION unset: session is null"
else bad "CODETEAM_SESSION unset: session is null" "${v:-exit $rc, want 7}"; fi

# 3. A folder outside any git repo.
(cd "$plain" && env -i PATH="$path" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_COMPILE_SLOTS=1 \
  CODETEAM_SLOT_DIR="$tmp/c3" CODETEAM_SESSION=s1 "$slot" cargo build >"$tmp/c3.out" 2>"$tmp/c3.err")
rc=$?
if v="$(holder_record "$tmp/c3.out" team=null session=s1 worktree=null tool=cargo)" && [ "$rc" = 7 ]; then
  ok "cwd outside git: worktree and team null, tool runs, exit 7"
else bad "cwd outside git: worktree and team null, tool runs, exit 7" "${v:-exit $rc, want 7}"; fi

# 4. A git that fails, in a real repo.
(cd "$proj" && env -i PATH="$tmp/gitstub:$path" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_COMPILE_SLOTS=1 \
  CODETEAM_SLOT_DIR="$tmp/c4" CODETEAM_SESSION=s1 "$slot" cargo build >"$tmp/c4.out" 2>"$tmp/c4.err")
rc=$?
if v="$(holder_record "$tmp/c4.out" team=null session=s1 worktree=null tool=cargo)" && [ "$rc" = 7 ]; then
  ok "failing git: worktree and team null, tool runs, exit 7"
else bad "failing git: worktree and team null, tool runs, exit 7" "${v:-exit $rc, want 7}"; fi

# 5. The slot write refused.
(cd "$proj" && env -i PATH="$path" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_COMPILE_SLOTS=1 \
  CODETEAM_SLOT_DIR="$tmp/c5" CODETEAM_SESSION=s1 PYTHONPATH="$tmp/sc" "$slot" cargo build >"$tmp/c5.out" 2>"$tmp/c5.err")
rc=$?
if [ "$rc" = 7 ] && grep -q '^pid=[0-9]' "$tmp/c5.out" && grep -q 'write refused' "$tmp/c5.err"; then
  ok "refused slot write: the tool still runs with its output and exit 7"
else bad "refused slot write: the tool still runs with its output and exit 7" "exit $rc, stderr [$(cat "$tmp/c5.err")]"; fi

# 6. Ungated: cargo --version takes no slot and writes nothing.
mkdir -p "$tmp/c6" && printf 'SENTINEL\n' > "$tmp/c6/slot0"
(cd "$proj" && env -i PATH="$path" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_COMPILE_SLOTS=1 \
  CODETEAM_SLOT_DIR="$tmp/c6" CODETEAM_SESSION=s1 "$slot" cargo --version >"$tmp/c6.out" 2>"$tmp/c6.err")
rc=$?
got="$(cat "$tmp/c6/slot0")"
if [ "$rc" = 7 ] && [ "$got" = SENTINEL ]; then ok "ungated cargo --version writes no record, exit 7"
else bad "ungated cargo --version writes no record, exit 7" "exit $rc, slot file [$got], want exit 7 and [SENTINEL]"; fi

# 7. Held: a nested gated build under CODETEAM_SLOT_HELD=1 takes no slot and writes nothing.
mkdir -p "$tmp/c7" && printf 'SENTINEL\n' > "$tmp/c7/slot0"
(cd "$proj" && env -i PATH="$path" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_COMPILE_SLOTS=1 \
  CODETEAM_SLOT_DIR="$tmp/c7" CODETEAM_SESSION=s1 CODETEAM_SLOT_HELD=1 "$slot" cargo build >"$tmp/c7.out" 2>"$tmp/c7.err")
rc=$?
got="$(cat "$tmp/c7/slot0")"
if [ "$rc" = 7 ] && [ "$got" = SENTINEL ]; then ok "CODETEAM_SLOT_HELD=1 writes no record, exit 7"
else bad "CODETEAM_SLOT_HELD=1 writes no record, exit 7" "exit $rc, slot file [$got], want exit 7 and [SENTINEL]"; fi

exit $fail
