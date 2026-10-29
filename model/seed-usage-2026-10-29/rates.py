#!/usr/bin/env python3
"""Hourly cost units (input 1, cache write 2, cache read 0.1, output 5) per team
and per model for the last N hours, plus today's top consumers."""
import json, glob, os, sys, collections
from datetime import datetime, timezone, timedelta
P = os.path.expanduser("~/.claude/projects")
hours = float(sys.argv[1]) if len(sys.argv) > 1 else 36
since = datetime.now(timezone.utc) - timedelta(hours=hours)
H = collections.defaultdict(collections.Counter)       # hour -> team/model
WHO = collections.Counter()                             # (team, session, agentType) today
MODEL = collections.Counter()
today = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
seen = set()
for team in ("moot", "bench", "aimodel"):
    for name, v in json.load(open(f"/Users/bob/devlop/team-{team}/team/sessions.json")).items():
        files = []
        for sid in [v["id"], *v.get("previous", [])]:
            files += [(f, "session") for f in glob.glob(f"{P}/*/{sid}.jsonl")]
            for f in glob.glob(f"{P}/*/{sid}/subagents/**/*.jsonl", recursive=True):
                meta = f[:-6] + ".meta.json"
                at = json.load(open(meta)).get("agentType", "?") if os.path.exists(meta) else "?"
                files.append((f, at))
        for f, kind in files:
            if datetime.fromtimestamp(os.path.getmtime(f), timezone.utc) < since: continue
            for line in open(f, errors="ignore"):
                if '"usage"' not in line: continue
                try: d = json.loads(line)
                except Exception: continue
                m = d.get("message") or {}
                u = m.get("usage") if isinstance(m, dict) else None
                if not u or d.get("type") != "assistant" or m.get("id") in seen: continue
                seen.add(m.get("id"))
                ts = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00"))
                if ts < since: continue
                c = (u.get("input_tokens", 0) + 2*u.get("cache_creation_input_tokens", 0)
                     + 0.1*u.get("cache_read_input_tokens", 0) + 5*u.get("output_tokens", 0)) / 1e6
                mdl = (m.get("model") or "?").replace("claude-", "")
                if mdl == "<synthetic>": continue
                h = ts.astimezone().strftime("%m-%d %H")
                H[h][team] += c; H[h][mdl] += c; H[h]["total"] += c
                if ts.astimezone() >= today:
                    WHO[(team, name, kind)] += c; MODEL[mdl] += c
models = sorted({k for v in H.values() for k in v if k not in ("total", "moot", "bench", "aimodel")})
print("hour      total   moot  bench aimodel | " + " ".join(f"{x[:14]:>14}" for x in models))
for h in sorted(H):
    v = H[h]
    print(f"{h}  {v['total']:6.1f} {v['moot']:6.1f} {v['bench']:6.1f} {v['aimodel']:6.1f} | " + " ".join(f"{v[x]:14.1f}" for x in models))
print("\ntoday by model:", {k: round(x, 1) for k, x in MODEL.most_common()})
print("\ntoday top 20 (team, session, kind):")
for k, x in WHO.most_common(20):
    print(f"  {x:7.1f}  {k}")
kinds = collections.Counter()
for (t, n, k), x in WHO.items(): kinds[k if k == "session" else k.split("-")[0]] += x
print("\ntoday by agent family:", {k: round(x, 1) for k, x in kinds.most_common()})
