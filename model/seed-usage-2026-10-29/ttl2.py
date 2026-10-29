"""Today's subagent calls: actual cache cost (5m writes 1.25, 1h writes 2.0,
reads 0.1, in units of base input price) against the same calls with a 1-hour TTL."""
import json, glob, os, collections
from datetime import datetime
P = os.path.expanduser("~/.claude/projects")
today = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
act = alt = 0.0; ttl = collections.Counter(); by = collections.Counter(); byalt = collections.Counter(); n = 0
for f in glob.glob(f"{P}/*/*/subagents/*.jsonl"):
    if not os.path.exists(f) or os.path.getmtime(f) < today: continue
    meta = f[:-6] + ".meta.json"
    fam = (json.load(open(meta)).get("agentType", "?") if os.path.exists(meta) else "?"); fam = fam if fam.startswith("bilby") else fam.split("-")[0]
    seen = set(); prev_t = prev_ctx = None
    for line in open(f, errors="ignore"):
        if '"usage"' not in line: continue
        d = json.loads(line); m = d.get("message") or {}
        if d.get("type") != "assistant" or not isinstance(m, dict): continue
        u = m.get("usage")
        if not u or m.get("id") in seen: continue
        seen.add(m.get("id")); n += 1
        t = datetime.fromisoformat(d["timestamp"].replace("Z","+00:00")).timestamp()
        if t < today: prev_t = t; continue
        cc = u.get("cache_creation") or {}
        w5 = cc.get("ephemeral_5m_input_tokens", u.get("cache_creation_input_tokens", 0) if not cc else 0)
        w1 = cc.get("ephemeral_1h_input_tokens", 0)
        ttl["5m"] += w5; ttl["1h"] += w1
        cw = u.get("cache_creation_input_tokens", 0); cr = u.get("cache_read_input_tokens", 0); inp = u.get("input_tokens", 0)
        a = inp + 1.25*w5 + 2*w1 + 0.1*cr
        ctx = inp + cw + cr
        gap = (t - prev_t) if prev_t else 0
        if prev_ctx and 300 <= gap < 3600 and ctx >= prev_ctx:
            b = inp + 0.1*prev_ctx + 2*max(0, ctx - prev_ctx - inp)
        else:
            b = inp + 2*cw + 0.1*cr
        act += a; alt += b; by[fam] += a; byalt[fam] += b
        prev_t, prev_ctx = t, ctx
print(f"subagent calls today: {n}; cache writes by TTL (M tok): 5m={ttl['5m']/1e6:.1f} 1h={ttl['1h']/1e6:.1f}")
print(f"actual  {act/1e6:8.1f} M base-input-token units")
print(f"1h TTL  {alt/1e6:8.1f}   change {100*(alt-act)/act:+.0f}%")
for k in sorted(by, key=lambda k: -by[k])[:8]:
    print(f"  {k:12} actual {by[k]/1e6:7.1f}  1h {byalt[k]/1e6:7.1f}  {100*(byalt[k]-by[k])/by[k]:+.0f}%")
