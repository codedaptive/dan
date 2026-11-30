from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def resume_here(display, cwd, sid, asked, had) -> bool:
    """Whether a launch resumes sid: asked, and its transcript is under the launch folder. A resume asked for a
    transcript that is only elsewhere says it starts fresh from the handoff."""
    resume = bool(asked) and host.transcript_here(cwd, sid)
    if asked and had and not resume:
        host.say_line(f"{display}: no transcript for {sid} under {cwd}; starting fresh from the handoff")
    return resume
