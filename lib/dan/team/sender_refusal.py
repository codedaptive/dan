"""sender_refusal: a `say` from inside a session must name that session as its sender.

A session that names another session as FROM sends under that name: the message is filed as the other session's, and
when that name is also the recipient (Kong's READY sent as Nagatha to Nagatha) it reaches no one. FROM is judged in the
session's own team (CODETEAM_MANIFEST), so a say on another team's manifest is checked too. `codeteam` is not
checked: tools post as codeteam from inside sessions (zone-guard.py, codeteam-land notify, `codeteam2 nudge`).
A CODETEAM_SESSION naming no session of its team is refused too; only an unset one, or FROM codeteam, is not checked."""
import shlex

from dan.ports.team_session_key import team_session_key


def _own_team(files, open_team, team, environ):
    """The team the session belongs to: the say's own when CODETEAM_MANIFEST is unset or is the same file."""
    manifest = environ.get("CODETEAM_MANIFEST")
    if not manifest or files.resolve(files.expanduser(manifest, strict=True)) == files.resolve(team.manifest):
        return team
    return open_team(manifest)


def sender_refusal(files, open_team, team, a, kind: str, text: str, environ) -> str | None:
    """None when the say may go ahead; else why it is refused, with the command to send it as this session when the
    session is known."""
    key = environ.get("CODETEAM_SESSION")
    if not key or a.sender.lower() == "codeteam":
        return None
    own = _own_team(files, open_team, team, environ)
    me = team_session_key(own, environ)
    if me is None:
        manifest = environ.get("CODETEAM_MANIFEST")
        manifest = files.expanduser(manifest, strict=True) if manifest else team.manifest
        return f"codeteam2 say: CODETEAM_SESSION={key} names no session of team {manifest}; nothing was sent."
    named = own.session(a.sender)
    if named is not None and named.key == me.key:
        return None
    return (f"codeteam2 say: this session is {me.display} (CODETEAM_SESSION={key}), "
            f"but FROM is {a.sender}; nothing was sent. Send it as {me.display}:\n"
            f"  codeteam2 say {team.manifest} {a.channel} {me.display} {kind} {a.to} {shlex.quote(text)}")
