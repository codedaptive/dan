"""Team.write_launch_script, bound in the class body in team/team.py."""
import os
import shlex
import uuid

from .load_v1 import v1
from .session import Session


def write_launch_script(self, s: Session, resume_sid=None, mail=None, first_prompt=None):
    """The script a session's pane runs. Like v1's launch script, minus the PID registry and
    the inbox: v2 knows the session's state from herdr and delivers messages as prompts. `mail`
    (a [codeteam] prompt) goes at the end of the first prompt, so a session started for mail
    takes it in its first turn. `first_prompt`, on a fresh start, is the whole first prompt instead
    (a lane ended by clear mode starts on `/seat-resume <key>`). `resume_sid` resumes only when its transcript is
    under the launch cwd; otherwise the start is fresh."""
    t = self.t
    # v1 decides whether [land] v55 needs a jj config; its failure is this launch's failure, text unchanged.
    v1.ensure_jj_config(t)
    seat = self.seat_env(s)
    cwd, display, _, role, _, _ = v1.launch_target(t, self.team_json(), s.key)
    flags = seat["flags"] + ["--add-dir", str(t.lane_dir(s.key) if s.kind == "lane" else t.root)]
    flags += ["--name", display, "--append-system-prompt-file", str(role)]
    handoff = t.ledger(s.key) / "reports" / "handoff.md"
    tail = f"\n\nMail waiting for you:\n{mail}" if mail else ""
    # Claude Code finds a transcript only under the cwd the session runs in; a sid recorded under another cwd
    # (the lane's folder moved) cannot be resumed, so it starts fresh with a new sid.
    if resume_sid and v1.transcript_of(os.path.realpath(cwd), resume_sid).exists():
        sid = resume_sid
        flags += ["--resume", sid, "codeteam v2 restarted you. Carry on with the work in progress; "
                  "new messages arrive as prompts that begin with [codeteam]." + tail]
    else:
        sid = str(uuid.uuid4())
        flags += ["--session-id", sid, first_prompt or _first_prompt(self.product, display, handoff, mail) + tail]
    lines = ["#!/bin/bash -l", f"# codeteam v2 launch script for {display} (written by codeteam2; do not edit)",
             f"cd {shlex.quote(str(cwd))} || {{ echo 'missing {cwd}'; exit 1; }}",
             "[ \"$(cat .claude/.gitignore 2>/dev/null)\" = '*' ] && rm -f .claude/settings.local.json",
             f"mkdir -p {shlex.quote(str(t.scratchpad(s.key)))} {shlex.quote(str(t.ledger(s.key) / 'memory' / 'auto'))}"]
    lines += [_export_line(name, value) for name, value in seat["exports"]]
    lines.append("exec " + " ".join(shlex.quote(x) for x in [v1.CLAUDE_BIN, *flags]))
    path = self.dir / "launch" / f"{s.key}.sh"
    path.write_text("\n".join(lines) + "\n")
    path.chmod(0o755)
    return path, sid


def _export_line(name, value):
    """One row of seat_env's exports as its script line: None unsets; PATH is double-quoted so the shell expands
    its $HOME and $PATH."""
    if value is None:
        return f"unset {name}"
    if name == "PATH":
        return f'export PATH="{value}"'
    line = f"export {name}={shlex.quote(str(value))}"
    if name == "GIT_SSH_COMMAND":
        # The Mac's own ssh agent, not herdr's forward of an attached terminal's, which dies when no terminal is
        # attached.
        return ('case "${SSH_AUTH_SOCK:-}" in *herdr*|"") s=$(launchctl getenv SSH_AUTH_SOCK 2>/dev/null); '
                '[ -n "$s" ] && export SSH_AUTH_SOCK="$s";; esac\n' + line)
    return line


def _first_prompt(product, display, handoff, mail):
    """A fresh start's first prompt, before the mail it carries."""
    first = (f"You are {display}, part of team {product}, running on codeteam v2 (herdr). Your role file "
             "is appended to your system prompt. Messages from the team arrive only as prompts that begin "
             "with [codeteam], delivered when your turn ends; you need no watcher, and `watch` only says "
             "whether mail is waiting. You reply and report with the say command your role file names. ")
    if handoff.exists():
        first += f"Your handoff from before is {handoff}: read it first. "
    # With mail in the first prompt, a lane once went straight at the work and skipped its role's
    # procedure (a request lead): name the procedure first (factory smoke run, 2026-10-26).
    return first + ("Mail is waiting below. Before you act on it, find in your role file how this kind of work is "
                    "done (for a zone: through a request lead in its own worktree, never edits in your own "
                    "checkout) and do it exactly that way. When it is done, or waiting on someone else, end your "
                    "turn." if mail else
                    "When the work is done, or waiting on someone else, end your turn.")
