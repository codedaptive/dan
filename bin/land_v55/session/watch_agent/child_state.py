host: object  # bin/watch-agent's globals (set by it before this file runs) or bin/codeteam's namespace (set by bind in land_v55/session/__init__.py): read at call time


def child_state(meta_path, seen):
    """(kind, line) of one child helper: its state from helper_state on its own transcript, and a line naming its id,
    its description, that state and since when. A child already in seen is a cycle in the meta files: it is not read
    again and counts as quiet, so it is never taken for handed back or dead."""
    meta = host.json.loads(meta_path.read_text())
    agent = meta_path.name.removesuffix(".meta.json").removeprefix("agent-")
    if agent in seen:
        kind, what, since = "quiet", "a cycle among the helpers' meta files", ""
    else:
        kind, what, since = host.helper_state(meta_path.with_name(f"agent-{agent}.jsonl"), seen)
    return kind, f"helper {agent} ({meta.get('description', '')}): {kind} since {since}: {what}"
