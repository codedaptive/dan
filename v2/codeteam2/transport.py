"""How a message reaches a session: one small interface, so the transport can change alone.

Today: PromptTransport types the message into the session's input through herdr (`agent prompt`),
which herdr refuses while the agent is in a dialog. Planned: MootPushTransport, once moot's MCP
server supports the MCP specification's push message (Bob, 2026-10-24, on moot's ledger of planned
work): each message becomes a QueueKit item in the team's estate, and moot pushes it to the
session it is addressed to. The loop's rules (deliver only when ready, one per turn, put back a
prompt that started no turn) stay as they are; only `deliver` changes.
"""
from .herdr import HerdrError


class Refused(Exception):
    """The session could not take the message now (blocked, gone); the loop holds it until something
    changes for the session (its herdr status, or a completed turn), then tries again."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class PromptTransport:
    name = "herdr-prompt"

    def __init__(self, herdr):
        self.herdr = herdr

    def deliver(self, agent_name, text):
        try:
            self.herdr.agent_prompt(agent_name, text)
        except HerdrError as e:
            raise Refused(e.code)


class MootPushTransport:
    """Not built yet: waits on moot's MCP push support. Shape, for whoever builds it (codeteam v2
    or forge): enqueue the message as a QueueKit item addressed to the session's agent, carrying the
    store's id, and let moot push it; mark it delivered when moot reports the push accepted."""
    name = "moot-push"

    def __init__(self, *_, **__):
        raise NotImplementedError("moot push: planned once moot's MCP server supports push")
