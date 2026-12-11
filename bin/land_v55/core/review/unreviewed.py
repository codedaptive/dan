# unreviewed: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def unreviewed(fr):
    done = {w for r in fr["rounds"] for w in r["wos"]}
    return [x for x in fr["landed"] if x["wo"] not in done]
