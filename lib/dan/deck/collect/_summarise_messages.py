"""_summarise_messages: the messages.db summary from an open database and the window counts _MailSummary keeps."""


def _top5(counts):
    return [[name, n] for name, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]]


def _summarise_messages(db, now, counts, waiting):
    # The newest 200 serve each session's "recent messages"; the snapshot's own list keeps the newest 10.
    recent = [{**{key: row[key] for key in ("id", "ts", "sender", "kind", "recipient", "target")},
               "text": " ".join(row["body"].split())[:80]}
              for row in db.previews(limit=200, characters=400)]
    return {"hourly": counts["hourly"], "last_hour": counts["hourly"][23], "top_senders": _top5(counts["senders"]),
            "top_recipients": _top5(counts["recipients"]), "broadcasts_today": counts["broadcasts"], **waiting,
            "delivered_today": counts["delivered"],
            "last": [{k: r[k] for k in ("id", "ts", "sender", "kind", "recipient", "target", "text")}
                     for r in recent[:10]],
            "recent": recent, "by_target": counts["by_target"],
            "max_id": db.latest_id()}
