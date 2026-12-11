from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


# R-2 (docs/RULINGS.md): codeteam posts nothing to `all`. v2 prompts every awake staff
# session with a message to `all`, so each post names only the sessions that act on it.
def ready_recipients(t, sender):
    """A READY goes to the other deciders. When the orchestrator is the only decider
    that list is empty and TO cannot be, so it names the orchestrator; deliver() never
    delivers to the sender, so nobody is prompted."""
    return ",".join(x for x in host.deciders(t) if x != sender) or t.orc_name()
