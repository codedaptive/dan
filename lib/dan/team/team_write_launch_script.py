"""Team.write_launch_script, bound in the class body in team/team.py."""
import shlex

from dan.model.team import Session
from dan.team.constants import CODETEAM2
from dan.team.team_launch_line import launch_line


def write_launch_script(self, s: Session, resume_sid=None, mail=None, first_prompt=None):
    """The script a session's pane runs. Like v1's launch script, minus the PID registry and
    the inbox: v2 knows the session's state from herdr and delivers messages as prompts. `mail`
    (a [codeteam] prompt) goes at the end of the first prompt, so a session started for mail
    takes it in its first turn. `first_prompt`, on a fresh start, is the whole first prompt instead
    (a lane ended by clear mode starts on `/seat-resume <key>`). `resume_sid` resumes only when its transcript is
    under the launch cwd; otherwise the start is fresh. A Codex seat instead resumes the thread its thread record
    names, and its prompt carries no mail."""
    target, exports, flags, refusal = launch_line(self, s, resume_sid, self.ports.clock.new_sid)
    if refusal:
        raise refusal
    if isinstance(flags, tuple):
        command, resumed = flags, flags[1] == "resume"
        sid = flags[2] if resumed else self.ports.clock.new_sid()
        mail = None
    else:
        command, resumed, sid = [target.claude_bin, *flags], flags[-2] == "--resume", flags[-1]
    cwd, display = target.cwd, target.display
    ledger = target.session_dir / "ledger"
    tail = f"\n\nMail waiting for you:\n{mail}" if mail else ""
    if resumed:
        first_prompt = ("codeteam v2 restarted you. Carry on with the work in progress; "
                        "new messages arrive as prompts that begin with [codeteam]." + tail)
    elif not first_prompt:
        first_prompt = _first_prompt(
            self.product, display, f"{CODETEAM2} handoff {self.manifest} --read", mail
        ) + tail
    lines = ["#!/bin/bash -l", f"# codeteam v2 launch script for {display} (written by codeteam2; do not edit)",
             f"cd {shlex.quote(str(cwd))} || {{ echo 'missing {cwd}'; exit 1; }}",
             "[ \"$(cat .claude/.gitignore 2>/dev/null | tr -d '[:space:]')\" = '*' ] && rm -f .claude/settings.local.json",
             f"mkdir -p {shlex.quote(str(target.session_dir / 'scratchpad'))} {shlex.quote(str(ledger / 'memory/auto'))}"]
    lines += [_export_line(name, value) for name, value in exports]
    lines.append("exec " + " ".join(shlex.quote(x) for x in [*command, first_prompt]))
    path = self.dir / "launch" / f"{s.key}.sh"
    self.ports.files.write_text(path, "\n".join(lines) + "\n", mode=0o755)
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
             "whether mail is waiting. You reply and report with the say command your role file names. "
             f"Read your handoff first: {handoff}. ")
    return first + ("Mail is waiting below. Before you act on it, find in your role file how this kind of work is "
                    "done (for a zone: through a request lead in its own worktree, never edits in your own "
                    "checkout) and do it exactly that way. When it is done, or waiting on someone else, end your "
                    "turn." if mail else
                    "When the work is done, or waiting on someone else, end your turn.")
