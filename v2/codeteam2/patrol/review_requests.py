"""review_requests: which reviewers to send a REQUEST about their waiting reviews, and the record of what was sent."""

# A reviewer is asked the first time its reviews wait, then each time its oldest passes one of these ages in hours
# (work order patrol-reviews-waiting, item 7): reminders that back off, so a long wait is not a message every round.
STEPS_H = (4, 8, 16, 32)


def review_requests(waits, sent) -> tuple[list[dict], dict]:
    """The rows of `waits` (review_waits) that are due a REQUEST, and the new record of what was sent. A row is due
    when its reviewer has no record, its oldest is a different review, or its oldest has passed a step the record
    has not. The new record holds the reviewers in `waits` only, so a reviewer with nothing waiting is forgotten."""
    due, new_sent = [], {}
    for row in waits:
        step = sum(1 for h in STEPS_H if row["hours"] >= h)
        was = sent.get(row["reviewer"])
        if not was or (was.get("wo"), was.get("requested")) != (row["wo"], row["requested"]) \
                or step > was.get("step", 0):
            due.append(row)
        new_sent[row["reviewer"]] = {"wo": row["wo"], "requested": row["requested"], "step": step}
    return due, new_sent
