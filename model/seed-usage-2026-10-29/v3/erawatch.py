"""Detect a team's move to codeteam v2 and log it as an era in slices.csv (run on every poke, before the sweep).
v2 marks a team with team/v2/up (v1's wake, tick and patrol skip a team while it exists). For team-moot, the first
time that file is seen, append a row: V2,<mtime of up>,,ERA: ... . slices.csv windows are team-moot's.
Also prints the sweep plumbing a v2 move could break: where agent files are installed and whether the tmux server
used for /model and /effort typing still has moot's windows.
Run: python3 -I erawatch.py"""
import os, csv, subprocess, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.expanduser("~/devlop/team-moot/team/v2/up")
SL = os.path.join(HERE, "slices.csv")
rows = list(csv.DictReader(open(SL)))
have = any(r["window"].startswith("V2") for r in rows)
if os.path.exists(UP) and not have:
    t = datetime.datetime.fromtimestamp(os.path.getmtime(UP)).isoformat(timespec="minutes")
    with open(SL, "a", newline="") as f:
        csv.writer(f).writerow(["V2", t, "", "ERA: team-moot moved to codeteam v2 (team/v2/up seen by erawatch.py): mail is the prompt, no watcher/tick/patrol wakes, batched delivery; launch settings unchanged from CTX1; sweep pairs unchanged at the move"])
    print(f"ERA V2 logged at {t}")
else:
    print("v2: " + ("already logged" if have else "team-moot not on v2"))
agents = os.path.expanduser("~/devlop/team-moot/team/claude/agents")
print(f"agent install dir: {agents} {'exists' if os.path.isdir(agents) else 'MISSING'}")
try:
    w = subprocess.run(["/opt/homebrew/bin/tmux", "-L", "codeteam-ui", "list-windows", "-a", "-F", "#S:#W"], capture_output=True, text=True, timeout=5).stdout.split()
    print(f"tmux codeteam-ui windows: {len(w)} (Moot: {sum('Moot' in x for x in w)})")
except Exception as e:
    print(f"tmux codeteam-ui: unavailable ({e.__class__.__name__})")
