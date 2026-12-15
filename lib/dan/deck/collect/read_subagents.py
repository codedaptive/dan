"""read_subagents: a session's running and recently finished subagents."""
import json
import os

from ._blocks import _blocks
from ._message import _message
from ._tail_window import _tail_window
from .cache import Cache

INTERRUPT = "[Request interrupted by user"


def _agent_tail(ports, jsonl, st, cache):
    """(last_state, tokens) from an unfinished agent's incremental transcript tail window."""
    sig = (st.inode, st.mtime_ns, st.size)
    hit = cache.subagents.get(str(jsonl))
    if not hit or hit[0] != sig:
        window = _tail_window(ports, jsonl, st, hit[3] if hit else None)
        records = window["records"]
        turns = [r for r in records if r.get("type") in ("user", "assistant")]
        if not turns:
            state = "?"
        elif _interrupted(turns[-1]):
            state = "interrupted"
        elif turns[-1]["type"] == "assistant" and not any(b.get("type") == "tool_use" for b in _blocks(turns[-1])):
            state = "ended"
        else:
            state = "in-turn"
        usage = next((_message(r)["usage"] for r in reversed(turns)
                      if r["type"] == "assistant" and _message(r).get("usage")), None)
        keys = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")
        tokens = None if usage is None else sum(usage.get(k) or 0 for k in keys)
        hit = cache.subagents[str(jsonl)] = (sig, state, tokens, window)
    return hit[1], hit[2]


def _interrupted(rec):
    """True when rec is a user record whose text starts with the interrupt marker."""
    if rec.get("type") != "user":
        return False
    content = _message(rec).get("content")
    texts = [content] if isinstance(content, str) else [b.get("text") for b in _blocks(rec) if b.get("type") == "text"]
    return any(isinstance(t, str) and t.startswith(INTERRUPT) for t in texts)


def _read_meta(ports, path, cache):
    """A subagent's meta.json, parsed again only when its (mtime_ns, size) changed: the agent rewrites it in place
    when it finishes, which changes the file's stat but not always its folder's. Raises OSError and ValueError."""
    st = ports.files.info(path)
    sig = (st.mtime_ns, st.size)
    hit = cache.metas.get(path)
    if not hit or hit[0] != sig:
        hit = cache.metas[path] = (sig, json.loads(ports.files.read_text(path)))
    return hit[1]


def _subagent(ports, folder, name, now, cache, max_age_s):
    agent_id = name[len("agent-"):-len(".meta.json")]
    jsonl = os.path.join(folder, f"agent-{agent_id}.jsonl")
    try:
        st = ports.files.info(jsonl)
        if now - st.mtime > max_age_s:
            return None
        meta = _read_meta(ports, os.path.join(folder, name), cache)
    except (OSError, ValueError):
        return None
    if not isinstance(meta, dict):
        return None
    finished = bool(meta.get("finished"))
    state, tokens = ("?", None) if finished else _agent_tail(ports, jsonl, st, cache)
    if state == "interrupted":
        finished, state, tokens = True, "?", None
    return {"id": agent_id, "type": meta.get("agentType"), "description": meta.get("description"),
            "depth": meta.get("spawnDepth", 1), "parent": meta.get("parentAgentId"), "finished": finished,
            "worktree": meta.get("inheritedWorktreePath"), "started": st.birth,
            "last_write": st.mtime, "last_state": state, "tokens": tokens}


def read_subagents(ports, session_dir, now, cache=None, max_age_s=21600):
    """The session's subagents written within max_age_s: running ones, and finished ones (their write time is
    what the waiting-on-a-finished-child flag compares). Transcript tails are read for unfinished agents only."""
    cache = cache or Cache()
    folder = os.path.join(session_dir, "subagents")
    agents = (_subagent(ports, folder, name, now, cache, max_age_s) for name in _meta_names(ports, folder, cache))
    return [a for a in agents if a]


def _meta_names(ports, folder, cache):
    """The folder's agent-*.meta.json names, sorted, from one scandir that is done again only when the folder's
    mtime_ns changed (a file added, removed or renamed); a file rewritten in place is _subagent's own stat's to
    see. [] when the folder cannot be read."""
    try:
        mtime = ports.files.info(folder).mtime_ns
        hit = cache.listings.get(folder)
        if not hit or hit[0] != mtime:
            names = sorted(n for n in ports.files.list_folder(folder)
                           if n.startswith("agent-") and n.endswith(".meta.json"))
            hit = cache.listings[folder] = (mtime, names)
    except OSError:
        return []
    return hit[1]
