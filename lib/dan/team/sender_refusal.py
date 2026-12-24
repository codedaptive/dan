import shlex

from dan.paths.env_name import env_name
from dan.team.tool_senders import TOOL_SENDERS

_MANIFEST = env_name("CODETEAM_MANIFEST")
_SESSION = env_name("CODETEAM_SESSION")


def _own_team(files, open_team, team, environ):
    """The team the session belongs to: the say's own when CODETEAM_MANIFEST is unset or is the same file."""
    manifest = environ.get(_MANIFEST)
    if not manifest or files.resolve(files.expanduser(manifest, strict=True)) == files.resolve(team.manifest):
        return team
    return open_team(manifest)


def sender_refusal(files, open_team, team, a, kind: str, text: str, environ) -> str | None:
    """None when the say may go ahead; else why it is refused, with the command to send it as this session when the
    session is known."""
    key = environ.get(_SESSION)
    if not key or a.sender.lower() in TOOL_SENDERS:
        return None
    own = _own_team(files, open_team, team, environ)
    me = own.session(key)
    if me is None:
        manifest = environ.get(_MANIFEST)
        manifest = files.expanduser(manifest, strict=True) if manifest else team.manifest
        return f"codeteam2 say: {_SESSION}={key} names no session of team {manifest}; nothing was sent."
    named = own.session(a.sender)
    if named is not None and named.key == me.key:
        return None
    return (f"codeteam2 say: this session is {me.display} ({_SESSION}={key}), "
            f"but FROM is {a.sender}; nothing was sent. Send it as {me.display}:\n"
            f"  codeteam2 say {team.manifest} {a.channel} {me.display} {kind} {a.to} {shlex.quote(text)}")
