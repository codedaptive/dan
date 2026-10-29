"""What happened around a reported hang. Window A..B (env HANG_WIN, default 2026-10-26T04:30,2026-10-26T07:30).
1) API calls per 5-minute bin across all codeteam teams (standing sessions and subagents), by model family.
2) The largest gaps with no calls at all, and per family.
3) Error lines in transcripts in the window: API errors, retries, timeouts, overloaded and rate-limit messages, by minute
   and session, with the first text of each kind.
Run: python3 -I hangprobe.py -> hangprobe.out"""
import glob, json, os, sys, collections, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
HERE = os.path.dirname(os.path.abspath(__file__))
A, B = os.environ.get("HANG_WIN", "2026-10-26T04:30,2026-10-26T07:30").split(",")
T0, T1 = agg.T(A), agg.T(B)
recs = pickle_recs = __import__("pickle").load(open(os.path.join(HERE, "calls.pkl"), "rb"))
BIN = 300
bins = collections.defaultdict(collections.Counter); times = collections.defaultdict(list)
last_before = {}; first_after = {}
for r in recs:
    a = agg.attribute(r["file"])
    if a["team"] == "other": continue
    who = f"{a['team']}:{a['name']}" + (f"/{a['agent']}" if a["kind"] == "sub" else "")
    for c in r["calls"]:
        t = c["t"]
        if not t or not c["fam"] or not (T0 <= t < T1): continue
        b = int((t - T0) // BIN); bins[b][c["fam"]] += 1; times["ALL"].append(t); times[c["fam"]].append(t)
def hm(t): return agg.datetime.fromtimestamp(t).strftime("%H:%M:%S")
o = [f"Window {A} to {B}. Calls per 5 min (all teams), by family:"]
fams = sorted({f for b in bins.values() for f in b})
o.append("time   " + " ".join(f"{f:>7s}" for f in fams) + "   total")
for b in range(int((T1 - T0) // BIN)):
    c = bins.get(b, {}); o.append(f"{hm(T0 + b * BIN)[:5]}  " + " ".join(f"{c.get(f, 0):7d}" for f in fams) + f"   {sum(c.values()):5d}")
o.append("\nLargest gaps between consecutive calls:")
for k, ts in times.items():
    ts = sorted(ts)
    gaps = sorted(((b - a, a, b) for a, b in zip(ts, ts[1:])), reverse=True)[:3]
    o.append(f"{k:7s} " + " | ".join(f"{g/60:5.1f} min {hm(a)}->{hm(b)}" for g, a, b in gaps))
# transcript error scan
ERR = re.compile(r'"isApiErrorMessage":\s*true|API Error|overloaded|rate.?limit|ECONNRESET|ETIMEDOUT|socket hang up|timed out|Request timed out|529|503 Service|502 Bad|retrying in', re.I)
ev = collections.Counter(); sample = {}; per_min = collections.Counter()
for f in glob.glob(os.path.join(agg.P, "-Users-bob-devlop-team-*", "**", "*.jsonl"), recursive=True):
    try:
        if os.path.getmtime(f) < T0: continue
    except OSError: continue
    a = agg.attribute(f); who = f"{a['team']}:{a['name']}" + ("/sub" if a["kind"] == "sub" else "")
    try:
        for l in open(f, errors="ignore"):
            if not ERR.search(l): continue
            try: d = json.loads(l)
            except ValueError: continue
            ts = d.get("timestamp")
            if not ts: continue
            t = agg.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
            if not (T0 <= t < T1): continue
            # only harness/system/api-error lines, not tool output that merely mentions the words
            typ = d.get("type"); sub = d.get("subtype") or ""
            msg = d.get("message") or {}
            api_err = d.get("isApiErrorMessage") or (typ == "system" and ("error" in sub or "retry" in sub.lower() or "api" in sub.lower()))
            if not api_err: continue
            text = json.dumps(msg.get("content") if isinstance(msg, dict) else d.get("content"))[:220] if (msg or d.get("content")) else json.dumps(d)[:220]
            kind = (sub or "api_error") + ": " + re.sub(r"\d+", "#", text)[:80]
            ev[(kind, who)] += 1; per_min[hm(t)[:5]] += 1; sample.setdefault(kind, (hm(t), who, text))
    except OSError:
        continue
o.append("\nHarness/API error lines per minute (minutes with any):")
o.append("  " + "  ".join(f"{m}={n}" for m, n in sorted(per_min.items())))
o.append("\nError kinds (count, session), first seen:")
by_kind = collections.defaultdict(list)
for (k, who), n in ev.items(): by_kind[k].append((n, who))
for k, lst in sorted(by_kind.items(), key=lambda kv: -sum(n for n, _ in kv[1])):
    t, who, text = sample[k]
    o.append(f"{sum(n for n, _ in lst):5d}  {k[:100]}\n        first {t} {who}: {text[:200]}\n        sessions: " + ", ".join(f"{w}({n})" for n, w in sorted(lst, reverse=True)[:8]))
open(os.path.join(HERE, "hangprobe.out"), "w").write("\n".join(o))
