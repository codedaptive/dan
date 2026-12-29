from dan.model.mail import RUNTIME


def record_delivery(rt, s, rec, msgs, text):
    """Records on rec that text, carrying msgs, was submitted to s and its turn is awaited, and logs it."""
    rec.update({"delivered_at": rt.clock.now(), "awaiting_turn": True, "last_mids": [m["id"] for m in msgs],
                "last_mid": None, "alerted": False, "delivered_seq": rec.get("seq"), "sent_text": text,
                "compacting": msgs[0]["kind"] == RUNTIME and msgs[0]["body"].startswith("/compact")})
    if rec["compacting"] and msgs[0]["id"] in (rec.get("refresh_mids") or ()):
        rec["refreshed_at"] = rec["delivered_at"]
    if msgs[0]["kind"] == RUNTIME and msgs[0]["body"] == "/clear":
        rec["cleared_at"] = rec["delivered_at"]
    rt.log(f"deliver {', '.join('#%d %s' % (m['id'], m['kind']) for m in msgs)} to {s.display}")
