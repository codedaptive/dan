import json
import os


def load(ctx, gd):
    p = os.path.join(gd, "codeteam-provenance.jsonl")
    out = []
    if ctx.ports.files.exists(p):
        for l in ctx.ports.files.read_text(p).splitlines():
            try: out.append(json.loads(l))
            except ValueError: pass
    return p, out
