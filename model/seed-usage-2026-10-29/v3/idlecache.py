"""How well does the prompt cache survive idle gaps? Standing sessions (main transcripts) in team-moot since 10-24 00:18:
for each call, the gap since that session's previous call, and the share of its prompt served from cache.
Split by model family. Also the $ lost: uncached/written tokens at write/input price minus what a cache read would cost. Writes idlecache.out."""
import pickle, os, sys, collections, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
HERE = os.path.dirname(os.path.abspath(__file__))
recs = pickle.load(open(os.path.join(HERE, "calls.pkl"), "rb"))
T0 = agg.T("2026-10-24T00:18")
BINS = [(0, 60, "<1m"), (60, 300, "1-5m"), (300, 900, "5-15m"), (900, 3600, "15-60m"), (3600, 1e9, ">60m")]
S = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0, 0.0, 0]))  # fam -> bin -> [prompt, cached, lost$, n]
for r in recs:
    if "/subagents/" in r["file"]: continue
    a = agg.attribute(r["file"])
    if a["team"] != "moot": continue
    prev = None
    for c in r["calls"]:
        if not c["fam"] or not c["t"] or c["t"] < T0: prev = c["t"]; continue
        pr = c["inp"] + c["w5"] + c["w1"] + c["rd"]
        if prev and pr > 20000:
            g = c["t"] - prev
            b = next(n for lo, hi, n in BINS if lo <= g < hi)
            p = agg.price(c["fam"], pr)
            lost = (c["inp"] * (p[0] - p[3]) + c["w5"] * (p[1] - p[3]) + c["w1"] * (p[2] - p[3])) / 1e6
            x = S[c["fam"]][b]; x[0] += pr; x[1] += c["rd"]; x[2] += lost; x[3] += 1
        prev = c["t"]
o = ["Standing sessions, moot, since 10-24 00:18. Per gap since the session's previous call: calls, cached share of prompt, $ lost to cache misses/writes (vs a cache read)"]
for fam, bins in S.items():
    o.append(f"\n{fam}:")
    for lo, hi, n in BINS:
        x = bins.get(n)
        if x and x[3]: o.append(f"  {n:7s} calls {x[3]:5d}  cached {x[1]/x[0]:6.1%}  lost ${x[2]:8.2f}  (${x[2]/x[3]:.3f}/call)")
open(os.path.join(HERE, "idlecache.out"), "w").write("\n".join(o))
