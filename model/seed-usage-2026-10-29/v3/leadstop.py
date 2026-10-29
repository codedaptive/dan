"""Request-lead outcomes in team-moot since v2 (10-27 20:34), split at CUT (env; default the handback fix 10-28 13:19)
by the lead's start time. Blocked leads are sorted by reason from their STATUS text:
forced hand-back (harness / handback-send-enforce / told to hand back / still running), pre-flight RED,
reviewer FAIL or stop rule, refusal (guard / auto mode / permission), other.
Run: python3 -I leadstop.py -> leadstop.out"""
import glob, json, os, datetime, sys, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from calibrate import outcome, final_report
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.expanduser("~/.claude/projects")
T0 = datetime.datetime(2026, 10, 27, 20, 34).timestamp()
CUT = datetime.datetime.fromisoformat(os.environ.get("CUT", "2026-10-28T13:19")).timestamp()
RS = [("forced hand-back", r"harness|handback-send-enforce|hand back (?:early|mid|before|while)|handed back (?:early|mid)|told to hand back|forced|still running|STILL RUNNING|has not returned"),
      ("pre-flight RED", r"pre-?flight[^.\n]{0,40}\bRED\b|\bRED\b[^.\n]{0,40}pre-?flight|RESCOPE"),
      ("reviewer FAIL / stop rule", r"reviewer[^.\n]{0,60}FAIL|FAIL[^.\n]{0,60}review|second review|stop rule|false passes|owned by|outside this zone"),
      ("refusal", r"refus|permission|auto mode|guard")]
C = collections.defaultdict(collections.Counter); ex = collections.defaultdict(list)
for f in glob.glob(f"{P}/-Users-bob-devlop-team-moot-*/*/subagents/agent-*.jsonl"):
    if os.path.getmtime(f) < T0: continue
    try: at = json.load(open(f[:-6] + ".meta.json")).get("agentType", "")
    except Exception: continue
    if not at.startswith("request-lead"): continue
    first = None
    for l in open(f, errors="ignore"):
        try: first = json.loads(l).get("timestamp")
        except ValueError: continue
        if first: break
    hb = final_report(f)
    if not first: continue
    t = datetime.datetime.fromisoformat(first.replace("Z", "+00:00")).timestamp()
    if t < T0: continue
    per = "after" if t >= CUT else "before"
    if hb is None: C[per]["no hand-back yet"] += 1; continue
    oc = outcome("request-lead", hb); C[per][oc] += 1
    if oc == "blocked":
        m = re.search(r"STATUS\W{0,6}blocked[\s\S]{0,400}", hb, re.I); s = m[0] if m else hb[:400]
        why = next((n for n, rx in RS if re.search(rx, s, re.I)), "other")
        C[per]["  blocked: " + why] += 1
        ex[(per, why)].append(s[:160].replace("\n", " "))
o = [f"request-lead runs since 10-27 20:34, by start: before / after {datetime.datetime.fromtimestamp(CUT):%m-%d %H:%M}"]
for per in ("before", "after"):
    o.append(f"\n{per}: " + ", ".join(f"{k} {v}" for k, v in sorted(C[per].items())))
o.append("\nexamples after the cut:")
for (per, why), v in ex.items():
    if per == "after":
        for s in v[:3]: o.append(f"  [{why}] {s}")
open(os.path.join(HERE, "leadstop.out"), "w").write("\n".join(o))
