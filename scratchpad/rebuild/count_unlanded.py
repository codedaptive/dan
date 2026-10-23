#!/usr/bin/env python3
"""Step 1a of BUILD-REBUILD.md, read-only: every moot worktree and branch holding work that
exchange does not have. Landed is judged by content (exchange holds the branch's version of
every file the branch changed), because lanes land work as squashed commits."""
import json, os, subprocess, sys, time
from pathlib import Path
X = os.path.expanduser("~/devlop/team-moot/exchange/mootx01-ee-integration-exchange")
def git(*a, cwd=X):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""
def kind(path):
    p = path.lower()
    if "/tests/" in p or "/test/" in p or p.startswith("tests/") or "tests.swift" in p or p.endswith("_tests.rs") or "/tests" in p: return "test"
    if p.endswith(".md") or p.startswith("docs/"): return "doc"
    return "code"
def unlanded_files(ref):
    base = git("merge-base", "exchange", ref).strip()
    if not base: return None
    files = [f for f in git("diff", "--name-only", base, ref).splitlines() if f]
    out = []
    for f in files:
        a = git("rev-parse", "-q", "--verify", f"{ref}:{f}").strip()
        b = git("rev-parse", "-q", "--verify", f"exchange:{f}").strip()
        if a != b: out.append(f)
    return out
rows = []
# 1. worktrees
wt, cur = [], {}
for line in git("worktree", "list", "--porcelain").splitlines() + [""]:
    if not line:
        if cur: wt.append(cur); cur = {}
        continue
    k, _, v = line.partition(" ")
    cur[k] = v or True
seen_branches = set()
for w in wt:
    path = w.get("worktree"); br = (w.get("branch") or "").replace("refs/heads/", "")
    if not path or not os.path.isdir(path): 
        rows.append({"kind": "worktree", "path": path, "branch": br, "missing": True}); continue
    if br: seen_branches.add(br)
    status = [l for l in git("status", "--porcelain", "--untracked-files=normal", cwd=path).splitlines() if l]
    st_files = [l[3:] for l in status]
    ref = "HEAD"
    files = unlanded_files(git("rev-parse", "HEAD", cwd=path).strip()) or []
    last = git("log", "-1", "--format=%ci", cwd=path).strip()
    try: mt = max((os.path.getmtime(os.path.join(path, f)) for f in st_files if os.path.exists(os.path.join(path, f))), default=0)
    except Exception: mt = 0
    rows.append({"kind": "worktree", "path": path, "branch": br, "committed_unlanded": files,
                 "uncommitted": st_files, "last_commit": last,
                 "last_edit": time.strftime("%Y-%m-%d %H:%M", time.localtime(mt)) if mt else ""})
# 2. branches with no worktree
for br in git("for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines():
    if br in seen_branches or br in ("exchange", "integration", "develop", "develop_1.1.x", "main") or br.startswith("snap/"): continue
    files = unlanded_files(br)
    if files:
        rows.append({"kind": "branch", "branch": br, "committed_unlanded": files,
                     "last_commit": git("log", "-1", "--format=%ci", br).strip()})
out = Path(os.path.expanduser("~/devlop/codeteam/scratchpad/rebuild/unlanded-2026-10-23.json"))
out.write_text(json.dumps(rows, indent=1))
held = [r for r in rows if r.get("committed_unlanded") or r.get("uncommitted")]
print(f"worktrees: {sum(1 for r in rows if r['kind']=='worktree')}, branches without a worktree holding work: {sum(1 for r in rows if r['kind']=='branch')}, holding un-landed work: {len(held)}")
