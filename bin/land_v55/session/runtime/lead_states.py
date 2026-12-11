from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def lead_states(wts: str, session) -> list[tuple[str, str, str, str]]:
    """(id, kind, what, since) for each lead a ledger row's tree field names as agent-<id>. The lead is looked for only
    among the helpers of the coordinator's session as it runs now (SPEC-api-retry-wait §4.6): its transcript is
    subagents/agent-<id>.jsonl in the folder named like session without its .jsonl.
    Found, it is read by watch-agent's helper_state (§4.4): kind is "handed
    back", "retry wait", "blocked", "quiet" or "dead" (dead includes its session having ended), and what is one line.
    Not found (no session, or no such transcript in it): (id, "not found", "", ""); a lead not found is never dead,
    since nothing records its end."""
    states = []
    for token in (x.strip() for x in wts.split(",")):
        if not token.startswith("agent-") or "/" in token:
            continue
        agent = token.removeprefix("agent-")
        transcript = host.Path(session).with_suffix("") / "subagents" / f"agent-{agent}.jsonl" if session else None
        if transcript is None or not transcript.is_file():
            states.append((agent, "not found", "", ""))
            continue
        kind, what, since = host.helper_state(transcript)
        states.append((agent, kind, " ".join(what.split()), since))
    return states
