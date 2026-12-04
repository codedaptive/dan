"""The message store: every message between sessions, durable and searchable.

The interface the rest of codeteam2 uses is the Store's public methods: add, get, pending, mark,
settle_held, release, drop, recent, after, counts. A QueueKit-backed store (moot) replaces this class by
offering the same methods; nothing else reads the database directly.

Shaped like a QueueKit item (id, queue, sender, recipient, kind, body, state, timestamps)
so the transport can move to moot (QueueKit items delivered by MCP push, once moot supports
push) without the rest of codeteam v2 changing. Until then the store is a SQLite file in the
team's folder and delivery is herdr's `agent prompt` (see the scheduler package).

States: queued (waiting for its recipient to be ready), delivered (handed to the session),
held (refused by the recipient, or prompted three times without starting a turn; it waits for a change),
dropped (a person or codeteam gave up).
Held mail returns to queued when the recipient's herdr status changes, it completes a turn, the loop
starts, or its no-turn episode ends when state_change_seq moves (DECISIONS 106). If a later [codeteam]
prompt in its transcript ends the episode, held messages its headers name are settled as delivered without
another attempt; only the rest are released (DECISIONS 193). A person can drop held mail.

flags is a bitmap of per-message facts (bit assignments in constants.py); a bit, once assigned, keeps its meaning.
A message with FLAG_NO_WAKE never starts its recipient: it waits while the
session is absent and is delivered once it runs.

A ride-along message (ride = 1) never starts or wakes its recipient: it waits and goes with the
next prompt that delivers something else (codeteam's own reports, such as patrol's; the spend
analysis, 2026-10-25: report stalls without waking the orchestrator each time).
"""
from .constants import FLAG_NO_TURN_NOTED, FLAG_NO_WAKE, RUNTIME  # noqa: F401
from .now import now  # noqa: F401
from .store import Store  # noqa: F401
from .store_init import SCHEMA  # noqa: F401
