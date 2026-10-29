"""v1 watcher overhead (checks the v2 report's item 3): in a team's standing-session transcripts, API calls whose
response runs a `codeteam watch` / `watch --now` command (reading mail or re-arming the watcher). Each such call
re-reads the full context. Counts and prices them per session, and as a share of the session's spend.
Run: TEAM=moot WIN=2026-10-24T00:18, python3 -I watchprobe.py -> watchprobe-<team>.out"""
import glob, json, os, sys, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
HERE = os.path.dirname(os.path.abspath(__file__))
TEAM = os.environ.get("TEAM", "moot")
A, B = os.environ.get("WIN", "2026-10-24T00:18,").split(",")
T0 = agg.T(A); T1 = agg.T(B) if B else agg.NOW
WATCH = re.compile(r"codeteam\s+watch\b|\bwatch\s+--now\b")
def fam_of(model):
    m = (model or "").lower()
    for f in ("opus", "sonnet", "haiku", "luna", "astra", "sol"):
        if f in m: return f
    return None
S = collections.defaultdict(lambda: dict(calls=0, usd=0.0, wcalls=0, wusd=0.0, wprompt=0, pcalls=0, pusd=0.0, pro=0.0))
for f in glob.glob(os.path.join(agg.P, f"-Users-bob-devlop-team-{TEAM}-*", "*.jsonl")):
    if os.path.getmtime(f) < T0: continue
    a = agg.attribute(f)
    if a["team"] != TEAM or a["kind"] != "main": continue
    seen = {}
    try:
        for l in open(f, errors="ignore"):
            if '"assistant"' not in l: continue
            try: d = json.loads(l)
            except ValueError: continue
            msg = d.get("message") or {}
            mid = msg.get("id"); u = msg.get("usage")
            if not mid or not u: continue
            ts = d.get("timestamp")
            t = agg.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp() if ts else None
            x = seen.setdefault(mid, dict(t=t, u=u, model=msg.get("model"), watch=False, other=False, text=0))
            x["u"] = u
            for b in msg.get("content") or []:
                if not isinstance(b, dict): continue
                if b.get("type") == "tool_use":
                    if WATCH.search(json.dumps(b.get("input"))): x["watch"] = True
                    else: x["other"] = True
                elif b.get("type") == "text": x["text"] += len(b.get("text") or "")
    except OSError:
        continue
    s = S[a["name"]]
    for x in seen.values():
        if not x["t"] or not (T0 <= x["t"] < T1): continue
        fam = fam_of(x["model"])
        if not fam: continue
        u = x["u"]; cc = u.get("cache_creation") or {}
        w1 = cc.get("ephemeral_1h_input_tokens", 0) or 0   # same split as spend.py
        w5 = (cc.get("ephemeral_5m_input_tokens", 0) or 0) if cc else (u.get("cache_creation_input_tokens", 0) or 0)
        inp, rd, out = u.get("input_tokens", 0) or 0, u.get("cache_read_input_tokens", 0) or 0, u.get("output_tokens", 0) or 0
        pr = inp + w5 + w1 + rd; p = agg.price(fam, pr)
        usd = (inp * p[0] + w5 * p[1] + w1 * p[2] + rd * p[3] + out * p[4]) / 1e6
        s["calls"] += 1; s["usd"] += usd
        if x["watch"]: s["wcalls"] += 1; s["wusd"] += usd; s["wprompt"] += pr
        # pure overhead: the call's only tool use is the watcher and it writes almost no text (no reply, no work)
        if x["watch"] and not x["other"] and x["text"] < 200: s["pcalls"] += 1; s["pusd"] += usd; s["pro"] += (rd * p[3] + out * p[4]) / 1e6
h = (T1 - T0) / 3600
o = [f"team-{TEAM} standing sessions, {A} to {B or 'now'} ({h:.1f} h). Watcher calls = API calls whose response runs codeteam watch / watch --now.",
     "session: calls | $ | watcher calls | watcher $ | share of session $ | median-ish prompt per watcher call"]
tc = tu = wc = wu = pc = pu = pr_ = 0
for n, s in sorted(S.items(), key=lambda kv: -kv[1]["wusd"]):
    if not s["calls"]: continue
    tc += s["calls"]; tu += s["usd"]; wc += s["wcalls"]; wu += s["wusd"]; pc += s["pcalls"]; pu += s["pusd"]; pr_ += s["pro"]
    o.append(f"{n[:28]:28s} calls {s['calls']:5d} | ${s['usd']:7.2f} | watch {s['wcalls']:5d} | ${s['wusd']:6.2f} | {s['wusd']/max(s['usd'], 1e-9):4.0%} | {s['wprompt']/max(1, s['wcalls'])/1e3:5.0f}k | pure {s['pcalls']:5d} ${s['pusd']:6.2f}")
o.append(f"TOTAL calls {tc} ${tu:.2f} | watcher calls {wc} ({wc/max(1, tc):.0%}) ${wu:.2f} ({wu/max(tu, 1e-9):.0%}) | ${wu/h*168:.0f}/week at this rate")
o.append(f"PURE (only the watcher, <200 chars of text): {pc} calls ({pc/max(1, tc):.0%}) ${pu:.2f} ({pu/max(tu, 1e-9):.0%}) | ${pu/h*168:.0f}/week. Upper bound = all watcher calls; lower bound = pure.")
o.append(f"PURE, reads + output only (a cold wake's cache rewrite moves to v2's mail prompt, so it is not saved): ${pr_:.2f} | ${pr_/h*168:.0f}/week")
o.append("WIN env and output file: " + os.environ.get("WIN", ""))
open(os.path.join(HERE, os.environ.get("OUT", f"watchprobe-{TEAM}.out")), "w").write("\n".join(o))
