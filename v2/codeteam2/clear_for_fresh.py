"""/clear before a fresh message (store.py): the loop's ("clear", key, mid) action."""
import time

from .transport import Refused


def clear_for_fresh(rt, s, mid: int, st: dict) -> None:
    """Type /clear into the session so its fresh message mid starts from an empty context (Runtime.clear). Nothing is
    typed while screen_hold holds (tried next tick). Typed: the session's record says mid was cleared (cleared_for,
    cleared_at), and plan delivers mid alone on a later tick; mid stays queued, and no turn is awaited (a slash
    command starts none). Refused: logged, nothing recorded, mid stays queued."""
    if rt.screen_hold(s, st, esc_ok=True):
        return
    rec = st.setdefault(s.key, {})
    rt.transcript(rec)      # found before the clear: the follow looks beside it (follow_clear)
    try:
        rt.transport.deliver(s.agent, "/clear")
    except Refused as e:
        rt.log(f"clear {s.display} for #{mid}: refused ({e.code}); #{mid} stays queued")
        return
    rec.update({"cleared_for": mid, "cleared_at": time.time()})
    rt.log(f"clear {s.display}: /clear typed; #{mid} goes alone in its next prompt")
