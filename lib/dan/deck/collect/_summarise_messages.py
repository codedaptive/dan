"""_summarise_messages: the messages.db summary from an open database and the window counts _MailSummary keeps."""


def _top5(counts):
    return [[name, n] for name, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]]


def _summarise_messages(db, now, counts, waiting):
    recent = []
    for row in db.previews(limit=200, characters=400):
        entry = {key: row[key] for key in ("id", "ts", "sender", "kind", "recipient", "target")}
        entry["text"] = " ".join(row["body"].split())[:80]
        note = row.get("note")
        if isinstance(note, str) and note.startswith(("forward to ", "forwarded to ", "queued for ")):
            entry["note"] = note
        recent.append(entry)
    return {"hourly": counts["hourly"], "last_hour": counts["hourly"][23], "top_senders": _top5(counts["senders"]),
            "top_recipients": _top5(counts["recipients"]), "broadcasts_today": counts["broadcasts"], **waiting,
            "delivered_today": counts["delivered"],
            "last": [entry.copy() for entry in recent[:10]],
            "recent": recent, "by_target": counts["by_target"],
            "max_id": db.latest_id()}
