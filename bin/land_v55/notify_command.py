from __future__ import annotations

import shlex


def notify_command(template: str, to: str, kind: str, text: str, fresh: bool) -> str:
    """The shell command a [land].notify template renders for one message: {to} and {text} shell-quoted, {kind} as
    given. {fresh} renders `--fresh` when fresh (v2's `codeteam2 say` then writes "fresh": true on the message record,
    so the loop clears the session before delivering it), else empty; a template without {fresh} sends every message
    unmarked."""
    return template.format(to=shlex.quote(to), kind=kind, text=shlex.quote(text), fresh="--fresh" if fresh else "")
