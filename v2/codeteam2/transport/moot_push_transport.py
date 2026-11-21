"""MootPushTransport: the planned transport through moot's MCP push."""


class MootPushTransport:
    """Not built yet: waits on moot's MCP push support. Shape, for whoever builds it (codeteam v2
    or forge): enqueue the message as a QueueKit item addressed to the session's agent, carrying the
    store's id, and let moot push it; mark it delivered when moot reports the push accepted."""
    name = "moot-push"

    def __init__(self, *_, **__):
        raise NotImplementedError("moot push: planned once moot's MCP server supports push")
