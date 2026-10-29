"""One-off: remove worktrees from before 2026-10-20's ledger change that will never be accepted:
not standing, not accepted on exchange, on no open ledger row, idle BUILD_IDLE_HOURS, unlocked,
nobody inside. Worktree and branch both go. --go to act."""
import sys, time, re, subprocess, importlib.machinery, importlib.util
from pathlib import Path
spec = importlib.util.spec_from_loader("ct", importlib.machinery.SourceFileLoader("ct", "/Users/bob/devlop/codeteam/bin/codeteam"))
ct = importlib.util.module_from_spec(spec); spec.loader.exec_module(ct)
t = ct.Team("/Users/bob/devlop/codeteam/teams/moot.toml"); team = ct.load_team(t); go = "--go" in sys.argv
repo = str(t.repo)
standing = {str(ct.lane_wt(t, n, r).resolve()) for n, r in team["lanes"].items()}
lane_dirs = tuple(str(t.lane_dir(n).resolve()) + "/" for n in team["lanes"])
ledgers = "".join((ct.lane_wt(t, n, r) / ".ledger.md").read_text(errors="ignore")
                  for n, r in team["lanes"].items() if (ct.lane_wt(t, n, r) / ".ledger.md").exists())
tiers = [(x, x) for x in (t.exchange, t.integration, t.base) if x]
cut = time.time() - ct.BUILD_IDLE_HOURS * 3600
n = kept_ledger = kept_lane = 0
for tr in ct._worktrees(t.repo):
    p = tr.get("worktree", ""); path = Path(p)
    if tr.get("bare") or not path.is_dir() or tr.get("locked"): continue
    rp = str(path.resolve()); br = str(tr.get("branch", "")).removeprefix("refs/heads/")
    if rp in standing or br.startswith(("snap/", "pin/", "lane/")): continue
    if not (rp.startswith(lane_dirs) or "/.claude/worktrees/" in rp): continue
    if path.name in ledgers or path.name.removeprefix("agent-") in ledgers or rp in ledgers:
        kept_ledger += 1; continue
    if ct._someone_inside(path) or ct._last_activity(path) >= cut: continue
    if re.match(r"stream/.+/[ab]$", br): continue                # gauntlet sides: the sweep's rule
    if ct._landed(repo, tr.get("HEAD", ""), tiers): continue   # accepted: the accepted sweep's job
    lane = next((x for x in team["lanes"] if rp.startswith(str(t.lane_dir(x).resolve()) + "/")), None)
    if not lane:
        mb = subprocess.run(["git", "-C", repo, "merge-base", tr.get("HEAD", ""), t.exchange], capture_output=True, text=True).stdout.strip()
        files = subprocess.run(["git", "-C", repo, "diff", "--name-only", mb, tr.get("HEAD", "")], capture_output=True, text=True).stdout.split()
        hits = {}
        for f in files:
            for x, r in team["lanes"].items():
                lp = (r.get("path") or "").rstrip("/")
                if lp not in ("", ".") and f.startswith(lp + "/"): hits[x] = hits.get(x, 0) + 1
        lane = max(hits, key=hits.get) if hits else None
    heads = [(x, subprocess.run(["git", "-C", str(ct.lane_wt(t, x, team["lanes"][x])), "rev-parse", "HEAD"],
              capture_output=True, text=True).stdout.strip()) for x in ([lane] if lane else team["lanes"])]
    if ct._landed(repo, tr.get("HEAD", ""), [h for h in heads if h[1]]): kept_lane += 1; continue  # in a lane, waiting for exchange
    n += ct._remove_wt(t, rp, "never accepted, on no ledger row", not go, drop_branch=True, branch=br)
print(f"{'removed' if go else 'would remove'} {n}; kept {kept_ledger} on open ledger rows, {kept_lane} in a lane waiting for exchange", flush=True)
