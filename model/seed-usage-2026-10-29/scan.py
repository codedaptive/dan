#!/usr/bin/env python3
"""Token use per codeteam session (main thread and its subagents), from transcripts."""
import json, glob, os, sys
from collections import defaultdict
from datetime import datetime
P = os.path.expanduser("~/.claude/projects")
rows = []
def scan(path):
    t = defaultdict(int); models = defaultdict(int); peak = 0; first = last = None; seen = set()
    for line in open(path, errors="ignore"):
        try: d = json.loads(line)
        except Exception: continue
        ts = d.get("timestamp")
        if ts:
            first = first or ts; last = ts
        m = d.get("message") or {}
        u = m.get("usage") if isinstance(m, dict) else None
        if not u or d.get("type") != "assistant": continue
        mid = m.get("id")
        if mid in seen: continue        # one API call can span several lines
        seen.add(mid)
        t["calls"] += 1
        for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"):
            t[k] += u.get(k) or 0
        ctx = (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0)
        peak = max(peak, ctx)
        models[m.get("model", "?")] += 1
    return t, models, peak, first, last
for team in ("moot", "bench", "aimodel"):
    sess = json.load(open(f"/Users/bob/devlop/team-{team}/team/sessions.json"))
    for name, v in sess.items():
        sid = v["id"]
        mains = glob.glob(f"{P}/*/{sid}.jsonl")
        subs = glob.glob(f"{P}/*/{sid}/**/*.jsonl", recursive=True)
        if not mains: continue
        main = max(mains, key=os.path.getsize)
        t, models, peak, first, last = scan(main)
        st = defaultdict(int); smodels = defaultdict(int); speak = 0
        for s in subs:
            a, b, c, *_ = scan(s)
            for k, x in a.items(): st[k] += x
            for k, x in b.items(): smodels[k] += x
            speak = max(speak, c)
        rows.append(dict(team=team, name=name, main=dict(t), models=dict(models), peak=peak,
                         first=first, last=last, subs=len(subs), sub=dict(st), submodels=dict(smodels), subpeak=speak))
json.dump(rows, open(sys.argv[1], "w"), indent=1)
print(len(rows), "sessions")
