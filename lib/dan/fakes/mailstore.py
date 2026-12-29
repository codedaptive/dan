"""An in-memory team's mailbox. Logic tests can advance the ISO timestamp explicitly."""
from dan.fakes.clock import FakeClock
from dan.model.errors import MailError
from dan.model.mail import RUNTIME, Drop, log_line
from dan.timefmt.stamp import stamp


class FakeMailStore:
    def __init__(self, clock: FakeClock, *, zone=None):
        self.zone = zone
        self.clock = clock
        self.read_only = False
        self.rows = {}
        self.log = []
        self._keys = {}

    def _writable(self, flags=0):
        if self.read_only:
            raise MailError("attempt to write a readonly database")
        if not -(2**63) <= flags < 2**63:
            raise MailError("flags outside signed 64-bit range")

    def add(self, channel, sender, kind, recipient, target, body, ride=False, flags=0, *, key=None):
        self._writable(flags)
        if key in self._keys:
            return self._keys[key]
        mid = len(self.rows) + 1
        self.rows[mid] = {"id": mid, "ts": stamp(self.clock.now(), zone=self.zone), "channel": channel, "sender": sender, "kind": kind.upper(),
                                   "recipient": recipient, "target": target, "body": body, "ride": int(bool(ride)), "flags": flags,
                                   "state": "queued", "attempts": 0, "delivered_at": None, "note": None}
        if kind.upper() != RUNTIME:
            self.log.append(log_line(stamp(self.clock.now(), zone=self.zone), mid, sender, kind, recipient, body))
        if key is not None:
            self._keys[key] = mid
        return mid

    def get(self, mid):
        return self.rows[mid].copy() if mid in self.rows else None

    def pending(self, target=None, held=False):
        states = {"queued", "held"} if held else {"queued"}
        return [m.copy() for m in self.rows.values()
                if m["state"] in states and (not target or m["target"] == target)]

    def mark(self, mid, state, note=None, flags=0, only_from=None):
        self._writable(flags)
        row = self.rows.get(mid)
        if row is None or (only_from is not None and row["state"] != only_from):
            return False
        row.update(state=state, note=note, flags=row["flags"] | flags)
        row["attempts"] += state != "queued"
        if state == "delivered":
            row["delivered_at"] = stamp(self.clock.now(), zone=self.zone)
        return True

    def settle_held(self, target, mids, note):
        wanted = set(mids)
        ids = [mid for mid in self._held(target) if mid in wanted]
        for mid in ids:
            self._writable()
            self.rows[mid].update(state="delivered", delivered_at=stamp(self.clock.now(), zone=self.zone), note=note)
        return ids

    def _held(self, target):
        return [mid for mid, m in self.rows.items() if m["target"] == target and m["state"] == "held"]

    def release(self, target, note):
        ids = self._held(target)
        for mid in ids:
            self._writable()
            self.rows[mid].update(state="queued", note=note)
        return ids

    def drop(self, mids, note, awaiting=()):
        waiting = set(awaiting)
        out = {}
        for mid in dict.fromkeys(mids):
            row = self.rows.get(mid)
            refusal = Drop.refusal(row and row["state"], mid in waiting)
            if not refusal:
                self._writable()
                row.update(state="dropped", note=note)
            out[mid] = refusal or Drop.DROPPED
        return out

    def recent(self, target=None, limit=20):
        rows = [m for m in self.after(0)
                if not target or m["target"] == target or m["sender"].lower() == target.lower()]
        return rows[-limit:] if limit > 0 else rows if limit < 0 else []

    def after(self, mid):
        return [m.copy() for i, m in self.rows.items() if i > mid and m["kind"] != RUNTIME]

    def counts(self):
        out = {}
        for m in self.rows.values():
            counts = out.setdefault(m["target"], {})
            counts[m["state"]] = counts.get(m["state"], 0) + 1
        return out

    def delivery_window(self, since):
        return [{k: m[k] for k in ("id", "ts", "state", "delivered_at")} for m in self.rows.values()
                if m["kind"] != RUNTIME and (m["state"] in ("queued", "held") or m["ts"] >= since
                                             or (m["delivered_at"] or "") >= since)]

    def delivery_parties(self, mid):
        row = self.rows.get(mid)
        return {key: row[key] for key in ("sender", "recipient", "target", "ride")} if row else None

    def previews(self, limit, characters):
        fields = ("id", "ts", "sender", "kind", "recipient", "target")
        out = []
        for row in reversed(self.rows.values()):
            if len(out) == limit:
                break
            if row["kind"] != RUNTIME:
                out.append({**{key: row[key] for key in fields}, "body": row["body"].split("\0", 1)[0][:max(characters, 0)]})
        return out

    def traffic(self):
        return [{k: m[k] for k in ("ts", "sender", "target", "kind")} for m in self.rows.values()]

    def latest_id(self):
        return max(self.rows, default=0)
