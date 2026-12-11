host: object  # bin/watch-agent's globals (set by it before this file runs) or bin/codeteam's namespace (set by bind in land_v55/session/__init__.py): read at call time


def children_of(transcript):
    """The helpers this helper started: {the Agent call's tool_use id: the child's .meta.json}, for each meta file
    beside the transcript whose parentAgentId is this helper's id."""
    agent = transcript.name.removesuffix(".jsonl").removeprefix("agent-")
    children = {}
    for meta_path in transcript.parent.glob("agent-*.meta.json"):
        meta = host.json.loads(meta_path.read_text())
        if meta.get("parentAgentId") == agent:
            children[meta.get("toolUseId")] = meta_path
    return children
