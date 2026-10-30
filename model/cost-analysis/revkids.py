"""revkids.py: how often a change-reviewer starts a coder, per team.
For team-moot and team-codegraph, over subagent runs whose meta file changed at or after T0, prints one line per
team: the number of change-reviewer runs, how many of them started a coder (a child whose agentType contains
"coder"), and the reviewer's children counted by agentType.
T0 = 2026-10-28T13:19-05:00 is the start of window A in normcost2.py's W, so the counts cover the same period as
its cost-per-feature windows. moot is the team normcost2.py measures; codegraph is the second team checked.
The counts measure rework run inside a review. Since REWORK-TO-LEAD (slices.csv) reviewers do not start coders, so
coders under a reviewer are expected only before it; the counts are not split at that time.
Run (from the repo root): python3 -I model/cost-analysis/revkids.py"""
import glob, json, os, collections, datetime as D
P = os.path.expanduser("~/.claude/projects"); T0 = D.datetime.fromisoformat("2026-10-28T13:19:00-05:00").timestamp()
for team in ("moot", "codegraph"):
    c = collections.Counter(); rv = set(); rv_with = set()
    for d in glob.glob(f"{P}/-Users-bob-devlop-team-{team}-*/*/subagents"):
        metas = {}
        for m in glob.glob(d + "/agent-*.meta.json"):
            if os.path.getmtime(m) < T0: continue
            try: metas[os.path.basename(m)[6:-10]] = json.load(open(m))
            except Exception: pass
        for k, x in metas.items():
            if x.get("agentType", "").startswith("change-reviewer"): rv.add((d, k))
            p = x.get("parentAgentId")
            if p in metas and metas[p].get("agentType", "").startswith("change-reviewer"):
                c[x.get("agentType")] += 1
                if "coder" in x.get("agentType", ""): rv_with.add((d, p))
    print(f"{team}: change-reviewer runs {len(rv)}, of which started a coder {len(rv_with)}; reviewer children by type {dict(c.most_common())}")
