import json
import os


def transcript_model(d):
    """The model that actually answered, from the agent's own transcript: subagents write to
    <session>/subagents/agent-<agent_id>.jsonl beside the session transcript."""
    t = d.get("transcript_path") or ""
    if d.get("agent_id") and t:
        t = os.path.join(t[:-6] if t.endswith(".jsonl") else t, "subagents", f"agent-{d['agent_id']}.jsonl")
    try:
        with open(t, "rb") as fh:
            fh.seek(0, 2); n = fh.tell(); fh.seek(max(0, n - 262144))
            lines = fh.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return ""
    # The latest API call's model (an `api-request` record, written before the tools run), else the latest reply's.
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
