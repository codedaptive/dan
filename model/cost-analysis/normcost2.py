"""Cost per feature, normalized: what one clean pass start to finish costs, with no redos, over accepted
(pushed) features only (team/settled.md, S-2).
Inputs: team-moot subagent transcripts (subagents/agent-*.jsonl) and their .meta.json files under
~/.claude/projects (agentType, parent, description), and the PUSHED lines of ~/devlop/team-moot/team/general.log.
A task = lane + task name (all lead attempts). For each task:
  first review = the earliest change-reviewer run in the FIRST lead attempt's tree. The cut = the time of its
               first report (first_verdict), else the time of its last transcript line.
  first pass = the first lead attempt up to the cut: the lead's own calls up to the cut, the first review's own
               calls up to the cut, + every other child started at or before it (pre-flight, mapper, test
               writer, coders, runner).
  redo       = everything else: the lead's and the first review's calls after the cut (a first review resumed
               after rework), children started after it (rework coders, re-reviews, second comment passes), and
               every later lead attempt for the same task.
               Rework coders started inside a review (a coder under a change-reviewer, and that coder's own
               children) count as redo even when they start before the cut.
Verdict = read_verdict of the first review's FIRST report: "VERDICT: PASS WITH FINDINGS|PASS|FAIL" when present,
else RESCOPE when the text says RESCOPE, else the first bare PASS WITH FINDINGS / PASS / FAIL word, else no
verdict. The first report, not the last, because a reviewer resumed after rework holds FAIL then PASS.
Rework (only for a task with a first review) = a second lead attempt; or the first review holding more than one report (it was resumed); or, in the
first lead attempt's tree, any coder run or other change-reviewer run started at or after the first review's start.
First-time-right = verdict PASS or PASS WITH FINDINGS and no rework, so PASS WITH FINDINGS counts only when no
rework followed. FAIL, RESCOPE, no verdict, or no change-reviewer run at all is never first-time-right.
A task is finished when its last lead attempt has a final report (calibrate.final_report), and pushed when
general.log has a PUSHED line for its lane and name at or after its first lead attempt's start.
Per window W (by the start of the task's first lead attempt) the per-feature figures cover pushed and reviewed
tasks only: count; redo share of $; first-time-right count and its share of the reviewed tasks and of all pushed
tasks (pushed but never reviewed included); clean-pass (normalized) $/task median;
normalized and actual $/feature means and their ratio; attempts/task; reviews/task. A window with none prints
"no pushed and reviewed tasks". Three counts are reported apart, each with its $, and always printed: pushed but
never reviewed; unpushed but finished; unfinished and not pushed.
Window D ends at NORMCOST2_D_END (ISO local time) when set, else now; its label shows the end only when NORMCOST2_D_END sets it.
Calls are priced through prices.py (call_usd). A call whose model has no price key is skipped, never priced at
zero, and counted per model in the last line of normcost2.out.
Run (from the repo root): NORMCOST2_D_END=2026-10-29T23:10 python3 -I model/cost-analysis/normcost2.py
  -> model/cost-analysis/normcost2.out (leave NORMCOST2_D_END unset to run D to now)"""
import glob, json, os, datetime, sys, re, collections, statistics
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # agg.py, prices.py and calibrate.py sit beside this file; -I leaves HERE off sys.path
import agg
import prices
from calibrate import final_report, seat_of
P = os.path.expanduser("~/.claude/projects")
T = lambda s: datetime.datetime.fromisoformat(s).timestamp()
def d_end(env=os.environ):
    """End of window D: NORMCOST2_D_END (ISO local time, e.g. 2026-10-29T23:10) when set, else now."""
    e = env.get("NORMCOST2_D_END")
    return T(e) if e else datetime.datetime.now().timestamp()

# Each window starts at a slices.csv row: A at HANDBACK-FIX, B at CEIL-medium, C at CEIL-medium-full, D at
# FIRSTTIME. D runs to d_end(): NORMCOST2_D_END=2026-10-29T23:10 stops it at REWORK-TO-LEAD; unset, it runs to now
# and also holds runs after REWORK-TO-LEAD. D's label shows its end only when the env var sets it.
_D_END = d_end()
W = [("A old roster (10-28 13:19-16:49)", T("2026-10-28T13:19"), T("2026-10-28T16:49")),
     ("B Opus request path (16:49-23:34)", T("2026-10-28T16:49"), T("2026-10-28T23:34")),
     ("C full Opus (23:34-07:55)", T("2026-10-28T23:34"), T("2026-10-29T07:55")),
     ("D first-time-right changes (07:55-%s)" % (datetime.datetime.fromtimestamp(_D_END).strftime("%H:%M")
                                                 if os.environ.get("NORMCOST2_D_END") else ""),
      T("2026-10-29T07:55"), _D_END)]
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

def read_verdict(text):
    """A change-reviewer verdict from one report's text: "PASS" | "PASS WITH FINDINGS" | "FAIL" | "RESCOPE" | None.
    An explicit "VERDICT: X" wins over any earlier bare word (a report can say "no FAIL findings" before its
    verdict); then RESCOPE anywhere; then the first bare verdict word; else None."""
    if not text: return None
    # up to 6 non-word chars between VERDICT and the word: ":", " ", markdown "**", and the quotes and escapes in a json.dumps'd handback.
    m = re.search(r"VERDICT\W{0,6}(PASS WITH FINDINGS|PASS|FAIL)", text)
    if m: return m.group(1)
    if "RESCOPE" in text: return "RESCOPE"
    m = re.search(r"\b(PASS WITH FINDINGS|PASS|FAIL)\b", text)
    return m.group(1) if m else None

def first_verdict(f):
    """(verdict, t_report, n_reports) for transcript f. A report is an assistant line holding a SubagentHandback
    tool_use (its input, as json.dumps) or an assistant message with stop_reason end_turn and non-empty text, the
    two forms calibrate.final_report reads. verdict = read_verdict of the FIRST report, t_report = ts() of its
    line, None when the line has no timestamp, n_reports = how many reports f holds. Not final_report, which
    returns the last SubagentHandback when there is one, else the last end_turn text (last_hb or last_text): a change-reviewer
    resumed after rework (REWORK-TO-LEAD, from 2026-10-29T23:10) holds FAIL then PASS, and S-2 asks about the first.
    No report, or f unreadable -> (None, None, 0)."""
    first = None; n = 0
    try:
        for l in open(f, errors="ignore"):
            if '"assistant"' not in l: continue
            try: d = json.loads(l)
            except ValueError: continue
            if d.get("type") != "assistant": continue
            m = d.get("message") or {}; blocks = m.get("content")
            if not isinstance(blocks, list): blocks = []
            hb = [b for b in blocks if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "SubagentHandback"]
            if hb: text = json.dumps(hb[0].get("input"))
            elif m.get("stop_reason") == "end_turn":
                text = " ".join(b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text")
                if not text.strip(): continue
            else: continue
            n += 1
            if first is None: first = (text, ts(d["timestamp"]) if d.get("timestamp") else None)
    except OSError:
        return (None, None, 0)
    if first is None: return (None, None, 0)
    return (read_verdict(first[0]), first[1], n)

def is_review(y): return (seat_of(y["at"]) or "") == "change-reviewer"

def task_rows(runs, push, verdict_of=first_verdict, report_of=final_report):
    """One row dict per (lane, task) from runs {(sid, aid): run} and push {(lane, task): [epoch, ...]}, in the
    shapes main() builds. Keys: lane, task, win, norm, total, finished, pushed, attempts, reviews, reviewed,
    verdict, rework, ftr; the rules are in the module docstring. verdict_of and report_of default to first_verdict
    and final_report and are parameters so tests can stub them with no transcript on disk."""
    kids = collections.defaultdict(list)
    for (sid, aid), x in runs.items():
        if x["parent"]: kids[(sid, x["parent"])].append((sid, aid))
    def tree(k):
        out, st = [], [k]
        while st:
            n = st.pop(); x = runs.get(n)
            if x: out.append(x); st += kids.get(n, [])
        return out
    # A coder under a change-reviewer, and that coder's own children, is rework run inside a review: redo, not
    # first pass, so it is left out of norm.
    # The reviewer role (agent catalog, sections/reviewer.md) tells reviewers not to start coders; such coders still appear in runs before REWORK-TO-LEAD (slices.csv).
    def under_review_coder(y):
        sid = y["f"].split("/")[-3]; cur = y; coder = False
        while cur and cur.get("parent"):
            if "coder" in cur["at"]: coder = True
            par = runs.get((sid, cur["parent"]))
            if par and is_review(par) and coder: return True
            cur = par
        return False
    tasks = collections.defaultdict(list)
    for k, x in runs.items():
        if x["at"].startswith("request-lead"): tasks[(x["lane"], x["task"])].append(k)
    rows = []
    for (lane, task), ks in tasks.items():
        ks.sort(key=lambda k: runs[k]["first"])
        fl = runs[ks[0]]
        t1 = tree(ks[0])
        rv = min((y for y in t1 if is_review(y)), key=lambda y: y["first"], default=None)
        verdict, t_report, n_reports = verdict_of(rv["f"]) if rv else (None, None, 0)
        # The cut is the first review's first report, else (no report, or no timestamp on it) its last line; no review, no cut.
        cut = (t_report if t_report is not None else rv["last"]) if rv else 1e18
        # The lead's and the first review's calls count only up to the cut: a first review resumed after rework
        # keeps running in the same transcript, and its calls after its first report are redo. Every other child
        # started at or before the cut counts whole.
        def first_pass_usd(y):
            return sum(u for t, u in y["calls"] if t <= cut) if y is fl or y is rv else sum(u for _, u in y["calls"])
        norm = sum(first_pass_usd(y) for y in t1 if y is fl or (y["first"] <= cut and not under_review_coder(y)))
        total = sum(sum(u for _, u in y["calls"]) for k in ks for y in tree(k))
        finished = report_of(runs[ks[-1]]["f"]) is not None
        # S-2: a push counts only when logged at or after the first lead attempt's start.
        pushed = any(t >= fl["first"] for t in push.get((lane, re.sub(r"-\d+$", "", task).lower()), []))
        reviews = len([y for k in ks for y in tree(k) if is_review(y)])
        rework = rv is not None and (len(ks) > 1 or n_reports > 1 or any(
            y is not rv and ("coder" in y["at"] or is_review(y)) and y["first"] >= rv["first"] for y in t1))
        rows.append(dict(lane=lane, task=task, win=win(fl["first"]), norm=norm, total=total, finished=finished,
                         pushed=pushed, attempts=len(ks), reviews=reviews, reviewed=reviews > 0, verdict=verdict,
                         rework=rework, ftr=verdict in ("PASS", "PASS WITH FINDINGS") and not rework))
    return rows

def window_lines(rows):
    """Three output lines per window of W. Line 1: the per-feature figures over pushed and reviewed tasks (the
    first-time-right count also shown as a share of all pushed tasks), or "no pushed and reviewed tasks". Line 2: pushed but never reviewed. Line 3: unpushed finished, and unfinished
    not pushed. Lines 2-3 are always printed, with counts of 0 too."""
    o = []
    for name, _, _ in W:
        p = [r for r in rows if r["win"] == name and r["pushed"]]
        R = [r for r in p if r["reviewed"]]; N = [r for r in p if not r["reviewed"]]
        U = [r for r in rows if r["win"] == name and r["finished"] and not r["pushed"]]
        X = [r for r in rows if r["win"] == name and not r["finished"] and not r["pushed"]]
        if R:
            nt = sum(r["norm"] for r in R); tt = sum(r["total"] for r in R); nftr = sum(r["ftr"] for r in R)
            mn = statistics.mean(r["norm"] for r in R); mt = statistics.mean(r["total"] for r in R)
            o.append(f"\n{name}: pushed and reviewed {len(R)} | redo share of $ {1 - nt/max(tt, 1e-9):.0%} | "
                     f"first-time-right {nftr} of {len(R)} reviewed ({nftr/len(R):.0%}), of {len(p)} pushed ({nftr/len(p):.0%}) | clean-pass median $/task {statistics.median(r['norm'] for r in R):.2f} | "
                     f"normalized $/feature mean {mn:.2f} | actual $/feature mean {mt:.2f} (x{mt/max(mn, 1e-9):.2f}) | "
                     f"attempts/task {statistics.mean(r['attempts'] for r in R):.2f} | reviews/task {statistics.mean(r['reviews'] for r in R):.1f}")
        else:
            o.append(f"\n{name}: no pushed and reviewed tasks")
        o.append(f"   pushed, never reviewed {len(N)} (${sum(r['total'] for r in N):.2f})")
        o.append(f"   unpushed (finished) {len(U)} (${sum(r['total'] for r in U):.2f}); "
                 f"unfinished, not pushed {len(X)} (${sum(r['total'] for r in X):.2f})")
    return o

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
    push = collections.defaultdict(list)
    for l in open(os.path.expanduser("~/devlop/team-moot/team/general.log"), errors="ignore"):
        m = re.match(r"^(\d{4}-\d\d-\d\d \d\d:\d\d) \| (?:Coord-)?([\w.-]+) \| PUSHED .*pushed feature ([^ ]+) to exchange", l)
        if m: push[(m[2], re.sub(r"-\d+$", "", m[3]).lower())].append(T(m[1].replace(" ", "T")))
    o = ["Per-feature figures over pushed and reviewed tasks only (S-2); pushed-unreviewed and unpushed tasks are counted apart. Normalized = one clean pass (first lead attempt up to the first report "
         "of its first review). Redo = everything after. First-time-right = first review PASS or PASS WITH FINDINGS, no rework."]
    o += window_lines(task_rows(runs, push))
    nu = sum(unpriced.values())
    o.append(f"\nunpriced calls skipped: {nu}" + (" (" + ", ".join(f"{k or '?'}: {v}" for k, v in unpriced.most_common()) + ")" if nu else ""))
    open(os.path.join(HERE, "normcost2.out"), "w").write("\n".join(o))

if __name__ == "__main__":
    main()
