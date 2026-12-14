# remote_check: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# ---------------------------------------------------------------- Stage 6 validation in a permanent clone
#
# [land.alphallm] host, path, suite and toolchain select a remote tier, with shell, distro and toolchain_fp for one
# reached through WSL (tier_host); [land.validate] selects a local tier.
# Push the commit into refs/codeteam/check/<first 12 hash characters> and run land-check there. Stage 6 records per-test outcomes
# in validation-results.jsonl; migrate check keeps its own results.jsonl rows.

REMOTE_CHECK = r"""#!/bin/sh
# codeteam land-check (installed by codeteam-land alpha-install): validation on one landing hash.
# usage: land-check <hash> <suite command> <toolchain-fingerprint-command> <expected fingerprint>
# LAND_LOG, when set, names the log instead of the hash: a load-failure rerun at the same hash keeps the run's log.
h=$1; suite=$2; fp_cmd=$3; want=$4
# Slow-compile survey (Bob, 2026-11-07): Swift warns for each function or expression over the limit, in the log.
[ -f "$HOME/land-slow.xcconfig" ] && export XCODE_XCCONFIG_FILE="$HOME/land-slow.xcconfig"
# ssh runs this with a bare PATH: rustup's toolchain first (it shadows Homebrew's rust), then Homebrew.
export PATH="$HOME/.cargo/bin:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"
got=$(sh -c "$fp_cmd" 2>&1 | shasum | cut -c1-16)
if [ "$got" != "$want" ]; then
  printf '{"hash":"%s","result":"toolchain","detail":"toolchain differs from the expected fingerprint (%s != %s): %s"}\n' \
    "$h" "$got" "$want" "$(sh -c "$fp_cmd" 2>&1 | tr '\n"' ' _' | cut -c1-300)"
  exit 2
fi
keep=""; for k in $LAND_KEEP; do keep="$keep -e $k"; done     # untracked inputs a suite needs (model weights)
build="-e cargo-target -e target -e .build -e .codegraph -e node_modules"    # warm build output, kept
# Python's bytecode caches are ignored files, which `git clean -fd` keeps, so a test that reads the tree saw the last
# run's (Orc-Aimodel #4014, D367): they go at each checkout, outside the kept folders, and the suite writes none.
export PYTHONDONTWRITEBYTECODE=1
git checkout -q -f --detach "$h" && git clean -q -fd $build $keep &&
  git clean -q -fdx $build -e DerivedData $keep -- ':(glob)**/__pycache__/' ':(glob)**/*.pyc' || {
  printf '{"hash":"%s","result":"error","detail":"checkout failed"}\n' "$h"; exit 2; }
t0=$(date +%s)
mkdir -p "$HOME/land-check-logs"
log="$HOME/land-check-logs/${LAND_LOG:-$h}.log"
hung=$(mktemp)
# A background job in non-interactive sh starts with SIGINT ignored, and `trap` cannot reset it. CPython ignores SIGPIPE
# and SIGXFSZ at startup. python resets all three, then execs the suite in this pid, so the watcher and `wait` follow it.
python3 -c 'import os, signal, sys; [signal.signal(s, signal.SIG_DFL) for s in (signal.SIGINT, signal.SIGPIPE, signal.SIGXFSZ)]; os.execvp(sys.argv[1], sys.argv[1:])' \
  sh -c "$suite" > "$log" 2>&1 & pid=$!
python3 - "$pid" "$log" "$hung" <<'PY' &
import collections
import os
import signal
import subprocess
import sys
import time

pid = int(sys.argv[1])
window = float(os.environ.get("CODETEAM_HANG_WINDOW", "600"))
pct = float(os.environ.get("CODETEAM_HANG_CPU_PCT", "1"))

def snapshot():
    rows = {}
    for line in subprocess.check_output(["ps", "-axo", "pid=,ppid=,time="], text=True).splitlines():
        child, parent, cpu = line.split()
        days, sep, clock = cpu.rpartition("-")
        seconds = 0.0
        for part in (clock if sep else cpu).split(":"):
            seconds = seconds * 60 + float(part)
        rows[int(child)] = (int(parent), seconds + (int(days) * 86400 if sep else 0))
    tree = {pid}
    while True:
        children = {child for child, (parent, _) in rows.items() if parent in tree}
        if children <= tree:
            return {child: rows[child][1] for child in tree if child in rows}
        tree.update(children)

last_cpu = snapshot()
total = sum(last_cpu.values())
started = changed = time.monotonic()
size = os.path.getsize(sys.argv[2])
samples = collections.deque([(started, total)])
while pid in last_cpu:
    time.sleep(15)
    cpu = snapshot()
    if pid not in cpu:
        break
    total += sum(max(0, seconds - last_cpu.get(child, 0)) for child, seconds in cpu.items())
    last_cpu = cpu
    tick = time.monotonic()
    grown = os.path.getsize(sys.argv[2])
    if grown != size:
        size, changed = grown, tick
    samples.append((tick, total))
    while len(samples) > 1 and samples[1][0] <= tick - window:
        samples.popleft()
    elapsed = tick - samples[0][0]
    if tick - changed < window or elapsed < window or total - samples[0][1] >= elapsed * pct / 100:
        continue
    # Mark before killing so the waiting shell can distinguish a hang from another failure.
    with open(sys.argv[3], "w") as mark:
        mark.write("hung")
    for child in [child for child in cpu if child != pid] + [pid]:
        try:
            os.kill(child, signal.SIGKILL)
        except ProcessLookupError:
            pass
    break
PY
watcher=$!
wait "$pid"; rc=$?
kill "$watcher" 2>/dev/null
wait "$watcher" 2>/dev/null
sanitize() {
  tr '\n"\\' '|_/' | tr -d '\000-\037' | cut -c1-6000
}
tail_=$(tail -n 60 "$log" | sanitize)
extra=''
if [ -s "$hung" ]; then
  r=hung
elif [ "$rc" -eq 0 ]; then
  r=pass
elif [ "$rc" -eq 8 ]; then
  r=error
  detail=$(tail -n 1 "$log" | tr -d '\n' | sanitize)
  extra=$(printf ',"detail":"%s"' "$detail")
else
  r=fail
fi
printf '{"hash":"%s","result":"%s","seconds":%s,"tail":"%s"%s}\n' "$h" "$r" "$(( $(date +%s) - t0 ))" "$tail_" "$extra"
rm -f "$hung"
"""
