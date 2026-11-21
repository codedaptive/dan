import json
import os


def load(gd):
    p = os.path.join(gd, "codeteam-provenance.jsonl")
    out = []
    if os.path.exists(p):
        for l in open(p):
            try: out.append(json.loads(l))
            except ValueError: pass
    return p, out
