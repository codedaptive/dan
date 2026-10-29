"""Classify every worktree of the mootx01-ee store: kind, age, dirty, merged, live process, hooks."""
import subprocess, re, os, time, json, collections
G = "/Users/bob/devlop/.repos/mootx01-ee.git"
def git(*a, cwd=G):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True).stdout
wts = []; cur = {}
for l in git("worktree", "list", "--porcelain").splitlines():
    if l.startswith("worktree "): cur = {"path": l[9:]}; wts.append(cur)
    elif l.startswith("HEAD "): cur["head"] = l[5:]
    elif l.startswith("branch "): cur["branch"] = l[7:].replace("refs/heads/", "")
    elif l == "detached": cur["branch"] = "(detached)"
    elif l.startswith("locked"): cur["locked"] = True
    elif l.startswith("prunable"): cur["prunable"] = True
targets = [r for r in ("exchange", "integration", "develop/1.1.x") if git("rev-parse", "--verify", "-q", r).strip()]
cwds = set()
for pid in subprocess.run(["pgrep", "-f", "claude|codex|make|swift|cargo"], capture_output=True, text=True).stdout.split():
    o = subprocess.run(["lsof", "-a", "-p", pid, "-d", "cwd", "-Fn"], capture_output=True, text=True).stdout
    for x in o.splitlines():
        if x.startswith("n"): cwds.add(os.path.realpath(x[1:]))
now = time.time(); out = []
for w in wts:
    p = w["path"]; k = ("agent" if "/.claude/worktrees/agent-" in p else "gauntlet" if re.search(r"-[ab]$", p) else
         "lane" if "/workcrews/" in p else "design/exchange" if "/design/" in p or "/exchange/" in p else "other")
    ex = os.path.isdir(p)
    ct = int(git("log", "-1", "--format=%ct", w.get("head", "HEAD")).strip() or 0)
    merged = any(subprocess.run(["git", "merge-base", "--is-ancestor", w.get("head", ""), t], cwd=G).returncode == 0 for t in targets) if w.get("head") else False
    dirty = bool(git("status", "--porcelain", "--untracked-files=no", cwd=p).strip()) if ex else False
    hooks = git("config", "core.hooksPath", cwd=p).strip() if ex else ""
    live = any(c == os.path.realpath(p) or c.startswith(os.path.realpath(p) + "/") for c in cwds) if ex else False
    out.append(dict(kind=k, path=p, branch=w.get("branch"), age_h=round((now - ct) / 3600, 1), merged=merged, dirty=dirty, exists=ex, live=live, hooks=hooks, locked=w.get("locked", False)))
json.dump(out, open("/Users/bob/devlop/codeteam/scratchpad/usage/wt.json", "w"), indent=1)
C = collections.Counter()
for o in out:
    st = "missing dir" if not o["exists"] else "live" if o["live"] else "dirty" if o["dirty"] else "merged, clean" if o["merged"] else "unmerged, clean"
    C[(o["kind"], st)] += 1
for k in sorted(C): print(f"{k[0]:16} {k[1]:18} {C[k]}")
ages = collections.Counter(("<1d" if o["age_h"] < 24 else "1-3d" if o["age_h"] < 72 else ">3d") for o in out if o["exists"] and not o["live"])
print("idle by last-commit age:", dict(ages))
print("hooksPath:", collections.Counter(o["hooks"] or "(none)" for o in out))
