"""Runtime.ingest_v1_inboxes: v1's inbox files brought into the store."""
from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.mail import FLAG_NO_WAKE
from dan.paths.new_stored_names import NEW_STORED


def ingest_v1_inboxes(self):
    """codeteam v1's process commands (push-up, approve, integrate, ...) still post their notes the
    v1 way, into the sessions' inbox files. Bring those into the store so they are delivered like
    any message (found in the smoke run: PUSHED notes were sitting unseen). A note to `all` goes to
    the orchestrator as usual, and to every other session only while it is awake."""
    import json as _json
    for s in self.team.sessions():
        box = self.team.ports.seats.inbox(s.key)
        if not self.files.is_dir(box):
            continue
        for f in sorted(self.files.glob(box, "*.json")):
            try:
                msg = _json.loads(self.files.read_text(f))
            except (OSError, ValueError):
                continue
            mid = self.store.add(msg.get("chan", "general"), msg.get("from", NEW_STORED.sender), msg.get("type", "NOTE"),
                                 msg.get("to", ""), s.key, msg.get("text", ""))
            if str(msg.get("to", "")).strip() == "all" and s.key != "orc" \
                    and msg.get("from") not in (seat_name(self.team.data.manifest, "orchestrator"), "orc"):
                self.store.mark(mid, "delivered", "to all from a lane: the orchestrator's copy is the one")
            elif str(msg.get("to", "")).strip() == "all" and s.key != "orc":
                self.store.mark(mid, "queued", "broadcast", flags=FLAG_NO_WAKE)
            read = box / "read"
            self.files.ensure_folder(read)
            self.files.move_atomic(f, read / f.name)
            self.log(f"v1 inbox -> #{mid} {msg.get('type')} from {msg.get('from')} for {s.display}")
