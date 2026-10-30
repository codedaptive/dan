"""Cost per feature, normalized: what one clean pass start to finish costs, with no redos.
Inputs: team-moot subagent transcripts (subagents/agent-*.jsonl) and their .meta.json files under
~/.claude/projects (agentType, parent, description), and the PUSHED lines of ~/devlop/team-moot/team/general.log.
A task = lane + task name (all lead attempts). For each task:
  first pass = the FIRST lead attempt, up to the end of its first change-reviewer run: the lead's own calls
               before that moment + every child started before it (pre-flight, mapper, test writer, coders,
               runner, the first review).
  redo       = everything else: the lead's calls after the first review, children started after it (rework
               coders, re-reviews, second comment passes), and every later lead attempt for the same task.
               Rework coders started inside a review (a coder under a change-reviewer, and that coder's own
               children) count as redo even when they start before the first review ends.
A task is finished when its last lead attempt has a final report, and pushed when general.log has a PUSHED line
for its lane and name. Per window W (by the start of the task's first lead attempt), over finished tasks only:
the count (and how many pushed); normalized $/task median and mean; actual (total) $/task mean; redo share of $;
tasks with no redo (count and share); attempts/task; reviews/task; and, when any were pushed, the pushed tasks'
normalized and actual $/feature means and their ratio. A window with no finished task prints "no finished tasks".
Calls are priced through prices.py (call_usd). A call whose model has no price key is skipped, never priced at
zero, and counted per model in the last line of normcost2.out.
Run (from the repo root): python3 -I model/cost-analysis/normcost2.py -> model/cost-analysis/normcost2.out"""
import glob, json, os, datetime, sys, re, collections, statistics
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # agg.py, prices.py and calibrate.py sit beside this file; -I leaves HERE off sys.path
import agg
import prices
from calibrate import final_report, seat_of
P = os.path.expanduser("~/.claude/projects")
T = lambda s: datetime.datetime.fromisoformat(s).timestamp()
# Each window starts at a slices.csv row: A at HANDBACK-FIX, B at CEIL-medium, C at CEIL-medium-full, D at
# FIRSTTIME. D runs to now, so it also holds runs after REWORK-TO-LEAD (2026-10-29T23:10).
W = [("A old roster (10-28 13:19-16:49)", T("2026-10-28T13:19"), T("2026-10-28T16:49")),
     ("B Opus request path (16:49-23:34)", T("2026-10-28T16:49"), T("2026-10-28T23:34")),
     ("C full Opus (23:34-07:55)", T("2026-10-28T23:34"), T("2026-10-29T07:55")),
     ("D first-time-right changes (07:55-)", T("2026-10-29T07:55"), datetime.datetime.now().timestamp())]
def ts(s): return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
def win(t): return next((n for n, a, b in W if a <= t < b), None)

def call_usd(model, usage):
    """$ for one assistant call from its transcript model name and usage block, priced from prices.PRICE.
    None when the model has no price key (never 0, so an unpriced call cannot read as free).
    Cache writes: the 1h count is cache_creation.ephemeral_1h_input_tokens; the 5m count is
    cache_creation.ephemeral_5m_input_tokens when the cache_creation breakdown is present, else the flat
    cache_creation_input_tokens (the two describe the same tokens, so only one is used)."""
    key = prices.price_key(prices.fam(model), model)
    if key is None: return None
    u = usage; cc = u.get("cache_creation") or {}
    w1 = cc.get("ephemeral_1h_input_tokens", 0) or 0
    w5 = (cc.get("ephemeral_5m_input_tokens", 0) or 0) if cc else (u.get("cache_creation_input_tokens", 0) or 0)
    inp, rd, out = u.get("input_tokens", 0) or 0, u.get("cache_read_input_tokens", 0) or 0, u.get("output_tokens", 0) or 0
    p = prices.price(key, inp + w5 + w1 + rd)
    return (inp * p[0] + w5 * p[1] + w1 * p[2] + rd * p[3] + out * p[4]) / 1e6

def main():
    runs = {}; unpriced = collections.Counter()
    for f in glob.glob(f"{P}/-Users-bob-devlop-team-moot-*/*/subagents/agent-*.jsonl"):
        if os.path.getmtime(f) < W[0][1]: continue
        try: meta = json.load(open(f[:-6] + ".meta.json"))
        except Exception: continue
        calls = []; first = last = None; seen = set(); prompt = None
        for l in open(f, errors="ignore"):
            try: d = json.loads(l)
            except ValueError: continue
            t = d.get("timestamp")
            if not t: continue
            t = ts(t); first = first or t; last = t
            m = d.get("message") or {}
            if prompt is None and d.get("type") == "user":
                c = m.get("content"); prompt = c if isinstance(c, str) else " ".join(b.get("text", "") for b in (c or []) if isinstance(b, dict))
            if d.get("type") == "assistant" and m.get("usage") and m.get("id") not in seen:
                seen.add(m.get("id")); mdl = m.get("model") or ""
                usd = call_usd(mdl, m["usage"])
                if usd is None: unpriced[prices.norm_model(mdl)] += 1; continue
                calls.append((t, usd))
        if not first: continue
        lane = f.split("workcrews-")[1].split("-")[0] if "workcrews-" in f else "?"
        runs[(f.split("/")[-3], os.path.basename(f)[6:-6])] = dict(f=f, at=meta.get("agentType", ""), parent=meta.get("parentAgentId"),
            first=first, last=last, calls=calls, lane=lane, task=agg.task_name(prompt, meta.get("description")))
    kids = collections.defaultdict(list)
    for (sid, aid), x in runs.items():
        if x["parent"]: kids[(sid, x["parent"])].append((sid, aid))
    def tree(k):
        out, st = [], [k]
        while st:
            n = st.pop(); x = runs.get(n)
            if x: out.append(x); st += kids.get(n, [])
        return out
    push = collections.defaultdict(list)
    for l in open(os.path.expanduser("~/devlop/team-moot/team/general.log"), errors="ignore"):
        m = re.match(r"^(\d{4}-\d\d-\d\d \d\d:\d\d) \| (?:Coord-)?([\w.-]+) \| PUSHED .*pushed feature ([^ ]+) to exchange", l)
        if m: push[(m[2], re.sub(r"-\d+$", "", m[3]).lower())].append(T(m[1].replace(" ", "T")))
    tasks = collections.defaultdict(list)
    for k, x in runs.items():
        if x["at"].startswith("request-lead"): tasks[(x["lane"], x["task"])].append(k)
    rows = []
    for (lane, task), ks in tasks.items():
        ks.sort(key=lambda k: runs[k]["first"])
        first_lead = ks[0]; fl = runs[first_lead]
        t1 = tree(first_lead)
        reviews = sorted((y for y in t1 if (seat_of(y["at"]) or "") == "change-reviewer"), key=lambda y: y["first"])
        cut = reviews[0]["last"] if reviews else 1e18
        # A coder under a change-reviewer, and that coder's own children, is rework run inside a review: redo, not
        # first pass, so it is left out of norm. sections/reviewer.md has reviewers not start coders; such coders
        # appear in runs before REWORK-TO-LEAD (slices.csv).
        def under_review_coder(y):
            sid = y["f"].split("/")[-3]; cur = y; coder = False
            while cur and cur.get("parent"):
                if "coder" in cur["at"]: coder = True
                par = runs.get((sid, cur["parent"]))
                if par and (seat_of(par["at"]) or "") == "change-reviewer" and coder: return True
                cur = par
            return False
        norm = sum(u for t, u in fl["calls"] if t <= cut) + sum(sum(u for _, u in y["calls"]) for y in t1 if y is not fl and y["first"] <= cut and not under_review_coder(y))
        total = sum(sum(u for _, u in y["calls"]) for k in ks for y in tree(k))
        rep = final_report(runs[ks[-1]]["f"])
        finished = rep is not None
        # A push counts for the task if logged at most 10 min before its first lead attempt starts, or any time after.
        pushed = any(t >= fl["first"] - 600 for t in push.get((lane, re.sub(r"-\d+$", "", task).lower()), []))
        # clean: redo spend (total - norm) under one cent.
        rows.append(dict(win=win(fl["first"]), norm=norm, total=total, finished=finished, pushed=pushed, attempts=len(ks),
                         reviews=len([y for k in ks for y in tree(k) if (seat_of(y["at"]) or "") == "change-reviewer"]), clean=total - norm < 0.01))
    o = ["Cost per feature, normalized = one clean pass (first lead attempt up to the end of its first review). Redo = everything after."]
    for name, a, b in W:
        rs = [r for r in rows if r["win"] == name and r["finished"]]
        if not rs: o.append(f"\n{name}: no finished tasks"); continue
        nt = sum(r["norm"] for r in rs); tt = sum(r["total"] for r in rs); pu = [r for r in rs if r["pushed"]]
        o.append(f"\n{name}: finished tasks {len(rs)} (pushed {len(pu)}) | normalized $/task median {statistics.median(r['norm'] for r in rs):.2f} mean {nt/len(rs):.2f} | "
                 f"actual $/task mean {tt/len(rs):.2f} | redo share of $ {1 - nt/max(tt, 1e-9):.0%} | tasks with no redo {sum(r['clean'] for r in rs)} ({sum(r['clean'] for r in rs)/len(rs):.0%}) | "
                 f"attempts/task {statistics.mean(r['attempts'] for r in rs):.2f} | reviews/task {statistics.mean(r['reviews'] for r in rs):.1f}")
        if pu:
            o.append(f"   pushed tasks: normalized $/feature mean {statistics.mean(r['norm'] for r in pu):.2f}, actual $/feature mean {statistics.mean(r['total'] for r in pu):.2f} "
                     f"(x{statistics.mean(r['total'] for r in pu)/max(statistics.mean(r['norm'] for r in pu), 1e-9):.2f})")
    nu = sum(unpriced.values())
    o.append(f"\nunpriced calls skipped: {nu}" + (" (" + ", ".join(f"{k or '?'}: {v}" for k, v in unpriced.most_common()) + ")" if nu else ""))
    open(os.path.join(HERE, "normcost2.out"), "w").write("\n".join(o))

if __name__ == "__main__":
    main()
