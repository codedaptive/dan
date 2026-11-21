# cmd_first_time: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_first_time(team, a):
    """Report prior recorded gate failures and findings or reverts within N days of landing; otherwise wait N days."""
    days = a.days if a.days is not None else ra(team)["first_time_days"]
    rows = [json.loads(l) for l in (team.dir / "landed.log").read_text().splitlines() if l.strip()]
    finds = list(all_findings(team))
    res = []
    for r in rows:
        if not r.get("hash") or len(r.get("wos", [])) != 1 or r["wos"][0].startswith(("docs-", "revert-")):
            continue
        w = r["wos"][0]
        t = dt.datetime.fromisoformat(r["time"]).timestamp()
        if a.since and r["time"] < a.since:
            continue
        before = [x for x in rows if x.get("wos") == [w] and x.get("result") and x["time"] < r["time"]]
        gate = sum(x["result"] == "the gate failed" for x in before)
        fs = [x["id"] for x in finds if w in x["wos"] and x["state"] != "dropped"
              and dt.datetime.fromisoformat(x["time"]).timestamp() - t <= days * 86400]
        rev = [x for x in rows if x.get("hash") and x.get("wos") == [f"revert-{w}"]
               and dt.datetime.fromisoformat(x["time"]).timestamp() - t <= days * 86400]
        bad = gate or fs or rev
        state = "no" if bad else "pending" if time.time() - t < days * 86400 else "yes"
        res.append({"wo": w, "zone": r.get("zone"), "feature": r.get("feature") or w, "landed": r["time"],
                    "review": r.get("review"), "gate_failures": gate, "findings": fs,
                    "reverted": bool(rev), "first_time": state})
    if a.json:
        print(json.dumps(res, indent=1))
        return
    for x in res:
        print(f"{x['first_time']:7} {x['wo']}  zone {x['zone']}  landed {x['landed'][:16]}  review {x['review']}  "
              f"gate {x['gate_failures']} findings {len(x['findings'])} reverted {x['reverted']}")
