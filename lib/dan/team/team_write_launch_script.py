"""Team.write_launch_script, bound in the class body in team/team.py."""
import shlex
from pathlib import Path

from dan.model.team import Session
from dan.team.team_seat_recovery import seat_recovery


def write_launch_script(self, s: Session, resume_sid=None, mail=None, first_prompt=None, *, exec_argv=None,
                        thread_id=None, codex_home=None):
    """The script a session's pane runs. Like v1's launch script, minus the PID registry and
    the inbox: v2 knows the session's state from herdr and delivers messages as prompts. `mail`
    (a [codeteam] prompt) goes at the end of the first prompt, so a session started for mail
    takes it in its first turn. `first_prompt`, on a fresh start, is the whole first prompt instead
    (a lane ended by clear mode starts on `/seat-resume <key>`). A fresh start carries the seat's recovery
    instructions: in the default first prompt, or, beside an explicit `first_prompt`, in a per-launch copy of the
    role file. `resume_sid` resumes a Claude Code session only
    when its transcript is under the launch cwd; otherwise the start is fresh. `exec_argv` (a Codex seat) runs in
    place of Claude Code: `resume_sid`, `mail` and `first_prompt` are unused, the sid is `thread_id` or a new one
    (a launch id, never a `codex queue` thread id), and `codex_home` is exported as CODEX_HOME. Only a Claude Code
    script removes a leftover .claude/settings.local.json."""
    files = self.ports.files
    seat = self.seat_env(s)
    target = self.ports.seats.launch_target(self.team_json(), s.key, resume_sid)
    cwd, display = target.cwd, target.display
    ledger = target.session_dir / "ledger"
    if exec_argv is None:
        argv, sid = _claude_argv(self, s, seat["flags"], target, resume_sid, mail, first_prompt)
        cleanup = ["[ \"$(cat .claude/.gitignore 2>/dev/null)\" = '*' ] && rm -f .claude/settings.local.json"]
    else:
        argv, sid = exec_argv, thread_id or self.ports.clock.new_sid()
        cleanup = []
    lines = ["#!/bin/bash -l", f"# codeteam v2 launch script for {display} (written by codeteam2; do not edit)",
             f"cd {shlex.quote(str(cwd))} || {{ echo 'missing {cwd}'; exit 1; }}",
             *cleanup,
             f"mkdir -p {shlex.quote(str(target.session_dir / 'scratchpad'))} {shlex.quote(str(ledger / 'memory/auto'))}"]
    lines += [_export_line(name, value) for name, value in seat["exports"]]
    if codex_home:
        lines.append(_export_line("CODEX_HOME", codex_home))
    lines.append("exec " + " ".join(shlex.quote(x) for x in argv))
    path = self.dir / "launch" / f"{s.key}.sh"
    files.write_text(path, "\n".join(lines) + "\n", mode=0o755)
    return path, sid


def _claude_argv(self, s, seat_flags, target, resume_sid, mail, first_prompt):
    """-> (Claude Code's argv for the seat, the session id it runs under)"""
    files = self.ports.files
    flags = seat_flags + ["--add-dir", str(target.session_dir if s.kind == "lane" else self.data.root)]
    role = target.role
    tail = f"\n\nMail waiting for you:\n{mail}" if mail else ""
    if resume_sid and target.transcript is not None and files.exists(target.transcript):
        sid = resume_sid
        start = ["--resume", sid, "codeteam v2 restarted you. Carry on with the work in progress; "
                 "new messages arrive as prompts that begin with [codeteam]." + tail]
    else:
        sid = self.ports.clock.new_sid()
        recovery = seat_recovery(files, self.product, self.manifest, target.display, target.session_dir)
        if not first_prompt:
            first_prompt = _first_prompt(self.product, target.display, recovery, mail) + tail
        elif files.exists(target.role):
            role = Path(f"{target.role}-recovery")
            files.write_text(role, f"{files.read_text(target.role)}\n\n{recovery}\n")
        start = ["--session-id", sid, first_prompt]
    flags += ["--name", target.display, "--append-system-prompt-file", str(role), *start]
    return [target.claude_bin, *flags], sid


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


def _first_prompt(product, display, recovery, mail):
    """A fresh start's first prompt, before the mail it carries."""
    first = (f"You are {display}, part of team {product}, running on codeteam v2 (herdr). Your role file "
             "is appended to your system prompt. Messages from the team arrive only as prompts that begin "
             "with [codeteam], delivered when your turn ends; you need no watcher, and `watch` only says "
             f"whether mail is waiting. You reply and report with the say command your role file names. {recovery} ")
    return first + ("Mail is waiting below. Before you act on it, find in your role file how this kind of work is "
                    "done (for a zone: through a request lead in its own worktree, never edits in your own "
                    "checkout) and do it exactly that way. When it is done, or waiting on someone else, end your "
                    "turn." if mail else
                    "When the work is done, or waiting on someone else, end your turn.")
