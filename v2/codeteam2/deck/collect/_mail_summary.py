"""_MailSummary: the messages.db summary kept between refreshes and updated from the rows that changed.
Over 150 lines: _MailSummary is one class, and its body is not split."""
import math
import sys
from bisect import bisect_left, bisect_right, insort

from ...store import RUNTIME
from ._epoch import _epoch
from ._new_target import _new_target


def _mail_change(index, entry, adding):
    if entry is None:
        return
    if adding:
        insort(index, entry)
    else:
        del index[bisect_left(index, entry)]


def _mail_group_change(groups, order, key, mid, adding):
    ids = groups.setdefault(key, [])
    if ids:
        _mail_change(order, (ids[0], key), False)
    _mail_change(ids, mid, adding)
    if ids:
        _mail_change(order, (ids[0], key), True)
    else:
        del groups[key]


class _MailSummary:
    """Retain non-RUNTIME rows in the SQL text window or waiting, with shared sorted epoch/group entries.
    Ride-along rows are retained and counted for the window like any other, but never counted as waiting.
    Sender, recipient, target, ride and non-RUNTIME kind-only edits are not detected; Store does not make them.
    A change into or out of RUNTIME changes the fetched ids when the row otherwise qualifies."""

    def __init__(self, inode):
        self.inode = inode
        self.fetched = []
        self.rows = {}
        self.epochs, self.deliveries, self.texts = [], [], []
        self.senders, self.recipients, self.targets = {}, {}, {}
        self.all_recipients = []
        self.midnight = None
        self.delivered_order, self.waiting_order = [], []
        self.waiting, self.waiting_ids, self.mail_ids = {}, {}, {}
        self.waiting_totals = {"queued": 0, "held": 0, "broadcasts_waiting": 0}
        self.rulings = set()

    def _toggle(self, row, adding):
        detector, sender, recipient, target, stamp, delivery, ride = row
        mid, ts, state, delivered_at = detector
        for index, entry in ((self.epochs, stamp), (self.deliveries, delivery),
                             (self.texts, (max(ts, delivered_at or ""), mid))):
            _mail_change(index, entry, adding)
        for groups, key, entry in ((self.senders, sender, stamp), (self.recipients, recipient, stamp)):
            if entry is None:
                continue
            index = groups.setdefault(key, [])
            _mail_change(index, entry, adding)
            if not index:
                del groups[key]
        if recipient.lower() == "all":
            _mail_change(self.all_recipients, stamp, adding)
        self._delivery_change(row, adding)
        if state in ("queued", "held") and not ride:
            self._waiting_change(mid, state, target, mid in self.rulings or recipient.lower() == "all", adding)
        if not adding:
            self.rulings.discard(mid)

    def _delivery_change(self, row, adding):
        detector, _, _, target, _, delivery, _ = row
        if delivery is not None and delivery[0] >= self.midnight:
            _mail_group_change(self.targets, self.delivered_order, target, detector[0], adding)

    def _waiting_change(self, mid, state, target, broadcast, adding):
        if target not in self.waiting:
            self.waiting[target] = _new_target()
        entry = self.waiting[target]
        step = 1 if adding else -1
        entry["waiting"] += step
        entry["held"] += (state == "held") * step
        entry["broadcasts"] += broadcast * step
        self.waiting_totals[state] += step
        self.waiting_totals["broadcasts_waiting"] += broadcast * step
        _mail_group_change(self.waiting_ids, self.waiting_order, target, mid, adding)
        if not broadcast:
            ids = self.mail_ids.setdefault(target, [])
            _mail_change(ids, mid, adding)
            if not ids:
                del self.mail_ids[target]
        if not entry["waiting"]:
            del self.waiting[target]

    def _set_midnight(self, midnight):
        # Only a local-midnight change needs a delivery recount, including when the clock moves back.
        if self.midnight == midnight:
            return
        self.midnight = midnight
        self.targets, self.delivered_order = {}, []
        for row in self.rows.values():
            self._delivery_change(row, True)

    def update(self, db, since, midnight):
        self._set_midnight(midnight)
        fetched = db.execute(
            "SELECT id, ts, state, delivered_at FROM messages WHERE kind != ? "
            "AND (ts >= ? OR delivered_at >= ? OR state IN ('queued','held')) ORDER BY id",
            (RUNTIME, since, since)).fetchall()
        # Keep the canonical detector tuples: retaining the new equal fetch as well would double those rows.
        if fetched == self.fetched:
            return
        start = bisect_left(self.fetched, (fetched[0][0],)) if fetched else len(self.fetched)
        retained = len(self.fetched) - start
        if fetched[:retained] == self.fetched[start:]:
            for detector in self.fetched[:start]:
                self._toggle(self.rows.pop(detector[0]), False)
            changed = fetched[retained:]
            self.fetched = self.fetched[start:]
            for detector in changed:
                self.fetched.append(self._replace(db, detector))
            return
        ids = {r[0] for r in fetched}
        for mid in self.rows.keys() - ids:
            self._toggle(self.rows.pop(mid), False)
        for i, detector in enumerate(fetched):
            if self.rows.get(detector[0], (None,))[0] != detector:
                self._replace(db, detector)
            fetched[i] = self.rows[detector[0]][0]
        self.fetched = fetched

    def _replace(self, db, detector):
        mid, ts, state, delivered_at = detector
        if mid in self.rows:
            self._toggle(self.rows[mid], False)
        sender, kind, recipient, target, ride = db.execute(
            "SELECT sender, kind, recipient, target, ride FROM messages WHERE id = ?", (mid,)).fetchone()
        # Repeated labels share strings; equal send/delivery times share both text and epoch entries.
        detector = (mid, ts, sys.intern(state), ts if delivered_at == ts else delivered_at)
        epoch = _epoch(ts)
        stamp = (epoch, mid) if epoch is not None else None
        delivery = None
        if state == "delivered":
            delivered = (_epoch(delivered_at) if delivered_at else epoch) or 0
            delivery = stamp if delivered == epoch else (delivered, mid)
        row = (detector, sys.intern(sender), sys.intern(recipient), sys.intern(target), stamp, delivery, bool(ride))
        self.rows[mid] = row
        if state in ("queued", "held") and kind == "RULING" and not ride:
            self.rulings.add(mid)
        self._toggle(row, True)
        return detector

    def _window_counts(self, now, midnight):
        hourly, previous = [], 0
        for hour in range(1, 25):
            # Strict epoch cutoffs put future rows in the newest bucket, just like max(now - t, 0).
            count = len(self.epochs) - bisect_right(self.epochs, (now - hour * 3600, math.inf))
            hourly.append(count - previous)
            previous = count
        return {"hourly": hourly[::-1],
                "senders": {k: len(v) - bisect_left(v, (midnight,)) for k, v in self.senders.items()},
                "recipients": {k: len(v) - bisect_left(v, (midnight,)) for k, v in self.recipients.items()},
                "broadcasts": len(self.all_recipients) - bisect_left(self.all_recipients, (midnight,)),
                "delivered": len(self.deliveries) - bisect_left(self.deliveries, (midnight,)),
                "by_target": {k: {**_new_target(), "delivered_today": len(self.targets[k])}
                              for _, k in self.delivered_order}}

    def _exclude_margin(self, counts, now, midnight, since):
        # Epoch tests alone can include rows outside the SQL text margin (the text-sorted prefix below since).
        # Only queued or held rows (ride-along ones too, though not counted as waiting) can be below since in this
        # fetch, so correct all groups in one waiting-bounded walk.
        for _, mid in self.texts[:bisect_left(self.texts, (since,))]:
            _, sender, recipient, target, stamp, delivery, _ = self.rows[mid]
            if stamp is not None:
                t = stamp[0]
                if now - t < 86400:
                    counts["hourly"][23 - int(max(now - t, 0) // 3600)] -= 1
                if t >= midnight:
                    counts["senders"][sender] -= 1
                    counts["recipients"][recipient] -= 1
                    counts["broadcasts"] -= recipient.lower() == "all"
            if delivery is not None and delivery[0] >= midnight:
                counts["delivered"] -= 1
                counts["by_target"][target]["delivered_today"] -= 1

    def _oldest(self, ids):
        # Pick the first nonempty timestamp, or the last empty one if every timestamp is empty.
        ts = None
        for mid in ids:
            ts = self.rows[mid][0][1]
            if ts:
                break
        return ts

    def _waiting_counts(self, by_target):
        # Emit delivered targets by first qualifying id, then waiting-only targets by first waiting id.
        # This is the order of a window pass then a waiting pass over rows scanned in id order; --json keeps it.
        for _, target in self.waiting_order:
            entry = dict(self.waiting[target])
            entry["oldest_waiting_ts"] = self._oldest(self.waiting_ids[target])
            entry["oldest_mail_ts"] = self._oldest(self.mail_ids.get(target, ()))
            if target in by_target:
                entry["delivered_today"] = by_target[target]["delivered_today"]
            by_target[target] = entry
        return dict(self.waiting_totals)

    def counts(self, now, midnight, since):
        counts = self._window_counts(now, midnight)
        self._exclude_margin(counts, now, midnight, since)
        for key in ("senders", "recipients"):
            counts[key] = {k: n for k, n in counts[key].items() if n}
        counts["by_target"] = {k: v for k, v in counts["by_target"].items() if v["delivered_today"]}
        return counts, self._waiting_counts(counts["by_target"])
