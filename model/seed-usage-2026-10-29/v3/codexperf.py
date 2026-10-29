"""Codex models in Claude Code, by team/role: where the Codex tokens went, and cache behaviour with each run's
first (necessarily cold) call excluded. Also Claude models for comparison. Writes codexperf.out."""
import pickle, os, sys, collections, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
HERE = os.path.dirname(os.path.abspath(__file__))
recs = pickle.load(open(os.path.join(HERE, "calls.pkl"), "rb"))
F0 = agg.T("2026-10-24T00:18")
S = collections.defaultdict(collections.Counter)
runlen = collections.defaultdict(list)
seen = set()
for r in recs:
    a = agg.attribute(r["file"])
    cs = [c for c in r["calls"] if c["fam"] and c["id"] not in seen]
    for c in cs: seen.add(c["id"])
    if not cs: continue
    fams = collections.Counter(c["fam"] for c in cs)
    for fam in fams:
        k = (a["team"], a["role"], fam)
        mine = [c for c in cs if c["fam"] == fam]
        runlen[k].append(len(mine))
        for i, c in enumerate(mine):
            pr = c["inp"] + c["w5"] + c["w1"] + c["rd"]
            s = S[k]
            s["calls"] += 1; s["tok"] += pr + c["out"]
            s["usd"] += agg.price(fam, pr)[0] * c["inp"] / 1e6 + agg.price(fam, pr)[3] * c["rd"] / 1e6 + agg.price(fam, pr)[1] * c["w5"] / 1e6 + agg.price(fam, pr)[2] * c["w1"] / 1e6 + agg.price(fam, pr)[4] * c["out"] / 1e6
            tag = "F_" if c["t"] >= F0 else ""
            if i == 0: s["first_calls"] += 1; continue
            for pre in ("", tag) if tag else ("",):
                s[pre + "n2"] += 1; s[pre + "p2"] += pr; s[pre + "rd2"] += c["rd"]
                if pr > 20000 and c["rd"] == 0: s[pre + "miss2"] += 1
o = ["team | role | model: calls, runs, median calls/run, $ | later-call cached share, later-call full-miss share (prompt>20k, no cache) | same in F (from 10-24 00:18)"]
tot = collections.Counter()
for k, s in S.items(): tot[k[2]] += s["tok"]
for fam in ("sol", "astra", "luna", "opus", "sonnet", "haiku"):
    o.append(f"\n== {fam}  (total tokens {tot[fam]/1e9:.2f}B)")
    for k, s in sorted(((k, s) for k, s in S.items() if k[2] == fam), key=lambda kv: -kv[1]["tok"])[:14]:
        if s["calls"] < 30: continue
        c2 = s["rd2"] / s["p2"] if s["p2"] else 0; m2 = s["miss2"] / s["n2"] if s["n2"] else 0
        fc = (s["F_rd2"] / s["F_p2"]) if s["F_p2"] else None; fm = (s["F_miss2"] / s["F_n2"]) if s["F_n2"] else None
        o.append(f"  {k[0]:8s} {k[1][:30]:30s} calls {s['calls']:6d} runs {len(runlen[k]):5d} med {statistics.median(runlen[k]):4.0f} ${s['usd']:7,.0f} tok share {100*s['tok']/tot[fam]:4.1f}% | cached {c2:5.1%} miss {m2:5.1%} | F: " +
                 (f"cached {fc:5.1%} miss {fm:5.1%} (n {s['F_n2']})" if fc is not None else "-"))
open(os.path.join(HERE, "codexperf.out"), "w").write("\n".join(o))
