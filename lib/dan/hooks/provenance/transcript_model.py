import json
import os


def transcript_model(ctx, d):
    t = d.get("transcript_path") or ""
    if d.get("agent_id") and t:
        t = os.path.join(t[:-6] if t.endswith(".jsonl") else t, "subagents", f"agent-{d['agent_id']}.jsonl")
    lines = ctx.read_tail(t, 262144)
    if lines is None:
        return ""
    for l in reversed(lines):
        if '"api-request"' not in l and '"assistant"' not in l: continue
        try: r = json.loads(l)
        except ValueError: continue
        if r.get("type") == "api-request":
            m = (r.get("params") or {}).get("model")
        elif r.get("type") == "assistant":
            m = (r.get("message") or {}).get("model")
        else:
            continue
        if m and m != "<synthetic>": return m
    return ""
