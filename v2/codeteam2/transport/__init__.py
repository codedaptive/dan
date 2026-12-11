"""How a message reaches a session: one small interface, so the transport can change alone.

Today: PromptTransport types the message into the session's input through herdr (`agent prompt`),
which herdr refuses while the agent is in a dialog. Planned: MootPushTransport, once moot's MCP
server supports the MCP specification's push message (Bob, 2026-10-24, on moot's ledger of planned
work): each message becomes a QueueKit item in the team's estate, and moot pushes it to the
session it is addressed to. The loop's rules (deliver only when ready, one per turn, put back a
prompt that started no turn) stay as they are; only `deliver` changes.
"""
from ..herdr import HerdrError  # noqa: F401
from .moot_push_transport import MootPushTransport  # noqa: F401
from .prompt_transport import PromptTransport  # noqa: F401
from .refused import Refused  # noqa: F401
