"""Move idle agent worktrees out of the repo store into <lane folder>/requests/<name>.
git worktree move keeps every file and commit. Skips locked, in-use and recently touched ones.
Usage: wtmove.py [--go]"""
import sys, time, subprocess, importlib.machinery, importlib.util
from pathlib import Path
spec = importlib.util.spec_from_loader("ct", importlib.machinery.SourceFileLoader("ct", "/Users/bob/devlop/codeteam/bin/codeteam"))
ct = importlib.util.module_from_spec(spec); spec.loader.exec_module(ct)
t = ct.Team("/Users/bob/devlop/codeteam/teams/moot.toml"); team = ct.load_team(t); go = "--go" in sys.argv
G = str(t.repo); git = lambda *a: subprocess.run(["git", "-C", G, *a], capture_output=True, text=True)
STORE = "/Users/bob/devlop/.repos/mootx01-ee.git/.claude/worktrees/"
lane_branch = {t.prefix + n: n for n in team["lanes"]}
moved = skipped = 0; nolane = []
for tr in ct._worktrees(t.repo):
    p = tr.get("worktree", "")
    if not p.startswith(STORE): continue
    path = Path(p); name = path.name; br = str(tr.get("branch", "")).removeprefix("refs/heads/")
    if not path.is_dir() or tr.get("locked") or ct._someone_inside(path) or time.time() - ct._last_activity(path) < 7200:
        skipped += 1; print(f"  skip {name} (locked, in use or recent)"); continue
    base = ""
    log = git("reflog", "show", "--format=%gs %H", f"refs/heads/{br}").stdout.strip().splitlines()
    if log: base = log[-1].split()[-1]
    lane = None
    if base:
        for b in git("branch", "--contains", base, "--format=%(refname:short)").stdout.split():
            if b in lane_branch: lane = lane_branch[b]; break
    if not lane:
        nolane.append(name); continue
    dest = t.lane_dir(lane) / "requests" / name
    if go:
        dest.parent.mkdir(parents=True, exist_ok=True)
        r = git("worktree", "move", p, str(dest))
        print(f"  {'moved' if r.returncode == 0 else 'FAILED'} {name} -> {lane}/requests {r.stderr.strip()[:100]}")
        moved += r.returncode == 0
    else:
        print(f"  would move {name} -> {lane}/requests"); moved += 1
print(f"{'moved' if go else 'would move'} {moved}; skipped {skipped}; lane unknown {len(nolane)}: {' '.join(nolane)}", flush=True)
