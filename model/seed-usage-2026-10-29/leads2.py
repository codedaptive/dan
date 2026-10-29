import json, glob, os, collections
from datetime import datetime
P = os.path.expanduser("~/.claude/projects")
today = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
first = []; gaps = collections.Counter(); gapcost = collections.Counter(); cw_after_gap = collections.Counter()
for meta in glob.glob(f"{P}/*/*/subagents/*.meta.json"):
    m = json.load(open(meta))
    if not m.get("agentType", "").startswith("bilby-coordinate"): continue
    f = meta[:-10] + ".jsonl"
    if not os.path.exists(f) or os.path.getmtime(f) < today: continue
    seen = set(); prev = None; n = 0
    for line in open(f, errors="ignore"):
        d = json.loads(line); msg = d.get("message") or {}
        if d.get("type") != "assistant" or not isinstance(msg, dict): continue
        u = msg.get("usage")
        if not u or msg.get("id") in seen: continue
        seen.add(msg.get("id")); n += 1
        t = datetime.fromisoformat(d["timestamp"].replace("Z","+00:00")).timestamp()
        ctx = u.get("input_tokens",0)+u.get("cache_creation_input_tokens",0)+u.get("cache_read_input_tokens",0)
        if n == 1: first.append(ctx)
        if prev:
            g = t - prev
            b = "<1m" if g < 60 else "1-5m" if g < 300 else "5-60m" if g < 3600 else ">1h"
            gaps[b] += 1
            c = (2*u.get("cache_creation_input_tokens",0) + 0.1*u.get("cache_read_input_tokens",0))/1e6
            gapcost[b] += c
            cw_after_gap[b] += u.get("cache_creation_input_tokens",0)/1e6
        prev = t
first.sort()
print("first-call context: median", first[len(first)//2]//1000, "k  min", first[0]//1000, "k  max", first[-1]//1000, "k")
for b in ("<1m","1-5m","5-60m",">1h"):
    print(f"gap {b:6} calls={gaps[b]:5}  cost={gapcost[b]:6.1f}  cache-written={cw_after_gap[b]:6.1f}M tok  per call={gapcost[b]/max(1,gaps[b]):.3f}")
