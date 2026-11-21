host: object  # set by bin/watch-agent before this file runs: its globals, read at call time


def text_of(rec):
    m = (rec or {}).get("message") or {}
    return " ".join(b.get("text", "") for b in (m.get("content") or [])
                    if isinstance(b, dict) and b.get("type") == "text")
