from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def type_checked(t, team, n, e, line, *, stop) -> bool:
    """Type line, then Enter, into session n's pane only when owned_pane finds the recorded claude owns it; an
    empty line sends Enter alone. True once typed. stop marks a stop key (/exit and its Enter); a message is any other line.
    Not owned: a message to a session recorded before identities were (its entry has no "birth") is typed anyway
    through type_into, with a log line; otherwise nothing is typed, "unknown owner: <pid>" goes into e and the
    registry entry of the same launch, and False is returned. Orc and the designer get nothing and no record.
    A probe that fails (owned_pane's, or type_into's tab lookup) types nothing: "owner probe failed: <what failed>"
    is recorded the same way and False is returned.
    Takes the registry lock only when it records a refusal: never call it while holding registry_txn."""
    try:
        return _type_if_owned(t, team, n, e, line, stop)
    except RuntimeError as ex:
        _record(t, n, e, "owner_probe_failed", f"owner probe failed: {ex}")
        return False


def _type_if_owned(t, team, n, e, line, stop) -> bool:
    pane = host.owned_pane(t, team, n, e)
    if pane:
        if line:
            host.tmux("send-keys", "-t", pane, "-l", line)
            host.time.sleep(0.5)
        host.tmux("send-keys", "-t", pane, "Enter")
        return True
    if host.typed_off(t, n):
        return False
    if not stop and "birth" not in e:
        host.say_line(f"{n}: no recorded identity; typed anyway")
        return host.type_into(t, team, n, line)
    _record(t, n, e, "unknown_owner", f"unknown owner: {e.get('pid')}")
    return False


def _record(t, n, e, key, what):
    """Stamp what into e[key] and the registry entry of the same launch, and say it."""
    text = f"{host.time.strftime('%Y-%m-%d %H:%M:%S')} {what}"
    e[key] = text
    with host.registry_txn(t) as reg:
        if n in reg and reg[n].get("launched_at") == e.get("launched_at"):
            reg[n][key] = text
    host.say_line(f"{n}: {what}")
