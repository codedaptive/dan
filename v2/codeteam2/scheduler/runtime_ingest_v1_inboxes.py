"""Runtime.ingest_v1_inboxes: v1's inbox files brought into the store."""
from ..store import FLAG_NO_WAKE


def ingest_v1_inboxes(self):
    """codeteam v1's process commands (push-up, approve, integrate, ...) still post their notes the
    v1 way, into the sessions' inbox files. Bring those into the store so they are delivered like
    any message (found in the smoke run: PUSHED notes were sitting unseen). A note to `all` goes to
    the orchestrator as usual, and to every other session only while it is awake."""
    import json as _json
    for s in self.team.sessions():
        box = self.team.t.inbox(s.key)
        if not box.is_dir():
            continue
        for f in sorted(box.glob("*.json")):
            try:
                msg = _json.loads(f.read_text())
            except (OSError, ValueError):
                continue
            mid = self.store.add(msg.get("chan", "general"), msg.get("from", "codeteam"), msg.get("type", "NOTE"),
                                 msg.get("to", ""), s.key, msg.get("text", ""))
            # v1: General always reaches the orchestrator; `all` reaches the other staff held, unwoken.
            # So a broadcast is prompted to the orchestrator (it acts on READY) and only recorded for
            # everyone else (found in the factory smoke run: Kong's READY never reached Orc).
            if str(msg.get("to", "")).strip() == "all" and s.key != "orc" \
                    and msg.get("from") not in (self.team.t.orc_name(), "orc"):
                # Only the orchestrator messages everyone (Bob, 2026-10-30). A v1 command run by a lane (push-up's
                # "PUSHED all") reaches the orchestrator alone; it routes the news to whoever needs it.
                self.store.mark(mid, "delivered", "to all from a lane: the orchestrator's copy is the one")
            elif str(msg.get("to", "")).strip() == "all" and s.key != "orc":
                # Prompted to an awake session, never a reason to start one (v1 holds it unwoken; an
                # awake v1 session sees it through its watcher). Factory smoke run: Nagatha waited
                # for a READY that had been only recorded, and the promote deadlocked.
                self.store.mark(mid, "queued", "broadcast", flags=FLAG_NO_WAKE)
            read = box / "read"
            read.mkdir(exist_ok=True)
            f.replace(read / f.name)
            self.log(f"v1 inbox -> #{mid} {msg.get('type')} from {msg.get('from')} for {s.display}")
