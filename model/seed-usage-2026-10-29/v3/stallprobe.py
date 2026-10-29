"""The 10-26 stall: for the 9 lanes Bob named (auto-mode classifier billing notice open in their tabs, cleared ~07:53),
per lane: the start of its longest silence in 03:30-08:10 (standing session plus its subagents), when it resumed, and the
silence length. Also the moot-wide subagent runs that started in the window and never handed back (killed by the stall).
Run: python3 -I stallprobe.py -> stallprobe.out"""
import pickle, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
from calibrate import seat_of, handbacks
HERE = os.path.dirname(os.path.abspath(__file__))
LANES = ["mootx01", "AriaMcpKit", "moot-mgr", "GeniusLocusKit", "CorpusKit", "PersistenceKit", "LocusKit", "ModelRuntimeKit", "SubstrateTypes"]
T0, T1 = agg.T("2026-10-26T03:30"), agg.NOW
recs = pickle.load(open(os.path.join(HERE, "calls.pkl"), "rb"))
HB = handbacks()
ts = collections.defaultdict(list); open_runs = []
for r in recs:
    a = agg.attribute(r["file"])
    if a["team"] != "moot": continue
    cs = [c["t"] for c in r["calls"] if c["fam"] and c["t"] and T0 <= c["t"] < T1]
    if not cs: continue
    ts[a["name"]] += cs
    if a["kind"] == "sub" and r["file"] not in HB:
        open_runs.append((min(cs), max(cs), a["name"], seat_of(a["agent"]) or a["agent"]))
def hm(t): return agg.datetime.fromtimestamp(t).strftime("%H:%M")
o = ["Longest silence per lane, 03:30 to now (standing session + its subagents):"]
starts = []
for lane in LANES:
    t = sorted(ts.get(lane, []))
    if len(t) < 2: o.append(f"{lane:18s} no calls"); continue
    g, a, b = max((y - x, x, y) for x, y in zip(t, t[1:]))
    starts.append(a); o.append(f"{lane:18s} silent {hm(a)} -> {hm(b)}  ({g/60:5.0f} min)")
others = sorted(n for n in ts if n not in LANES)
o.append("\nOther moot sessions, longest silence (for contrast):")
for n in others:
    t = sorted(ts[n])
    if len(t) < 2: continue
    g, a, b = max((y - x, x, y) for x, y in zip(t, t[1:]))
    o.append(f"{n[:18]:18s} silent {hm(a)} -> {hm(b)}  ({g/60:5.0f} min)")
o.append("\nSubagent runs active in the window with no handback (seat, lane, first -> last call):")
for a, b, lane, seat in sorted(open_runs):
    o.append(f"{seat[:20]:20s} {lane[:18]:18s} {hm(a)} -> {hm(b)}")
open(os.path.join(HERE, "stallprobe.out"), "w").write("\n".join(o))
