"""sender_refusal: a `say` from inside a session must name that session as its sender.

A session that names another session as FROM sends under that name: the message is filed as the other session's,
and a READY meant for someone else reaches no one. `codeteam` is not checked: tools post as codeteam from inside
sessions (zone-guard.py, codeteam-land notify, `codeteam2 nudge`)."""
import shlex


def sender_refusal(team, a, kind: str, text: str, environ) -> str | None:
    """None when the say may go ahead; else why it is refused, with the command to send it as this session."""
    key = environ.get("CODETEAM_SESSION")
    me = team.session(key) if key else None
    if me is None or a.sender.lower() == "codeteam":
        return None
    named = team.session(a.sender)
    if named is not None and named.key == me.key:
        return None
    return (f"codeteam2 say: this session is {me.display} (CODETEAM_SESSION={key}), "
            f"but FROM is {a.sender}; nothing was sent. Send it as {me.display}:\n"
            f"  codeteam2 say {team.manifest} {a.channel} {me.display} {kind} {a.to} {shlex.quote(text)}")
