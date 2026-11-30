"""Team.write_launch_script, bound in the class body in team/team.py."""
import json
import os
import shlex
import uuid

from ..launch_agent import launch_agent
from ..task_list_env import task_list_env
from ..task_list_unset import task_list_unset
from .constants import CODETEAM2, CT_HOME, V2_DIR
from .load_v1 import v1
from .session import Session


def write_launch_script(self, s: Session, resume_sid=None, mail=None, first_prompt=None):
    """The script a session's pane runs. Like v1's launch script, minus the PID registry and
    the inbox: v2 knows the session's state from herdr and delivers messages as prompts. `mail`
    (a [codeteam] prompt) goes at the end of the first prompt, so a session started for mail
    takes it in its first turn. `first_prompt`, on a fresh start, is the whole first prompt instead
    (a lane ended by clear mode starts on `/seat-resume <key>`). `resume_sid` resumes only when its transcript is
    under the launch cwd; otherwise the start is fresh."""
    t, team = self.t, self.team_json()
    # v1 decides whether [land] v55 needs a jj config; its failure is this launch's failure, text unchanged.
    v1.ensure_jj_config(t)
    cwd, display, agent, role, mode, model = v1.launch_target(t, team, s.key)
    if s.kind == "lane" and self.cfg.get("lane_model"):
        model = self.cfg["lane_model"]
    if s.kind == "staff" and self.cfg.get("staff_model"):
        model = self.cfg["staff_model"]
    agent = launch_agent(self.cfg, s.kind, s.key, agent)
    flags = []
    if agent:
        flags += ["--agent", agent]
    if model:
        flags += ["--model", model]
    if t.effort_of(s.key):
        flags += ["--effort", t.effort_of(s.key)]
    if mode:
        flags += ["--permission-mode", mode]
    if t.isolate:   # v1: project settings only, no MCP
        flags += ["--setting-sources", "project,local", "--strict-mcp-config"]
    flags += ["--settings", json.dumps(self.launch_settings(s.key, display))]
    if v1.MCP_FILE.exists() and self.cfg.get("mcp", True):
        flags += ["--mcp-config", str(v1.MCP_FILE)]
        # `[v2] mcp_extra`: more MCP servers for this team only (Bob, 2026-11-04: artificial-analysis is
        # team-codeteam's, not every session's). A path, or a list of paths; ~ is expanded.
        extra = self.cfg.get("mcp_extra") or []
        for x in ([extra] if isinstance(extra, str) else extra):
            flags += ["--mcp-config", os.path.expanduser(str(x))]
    flags += ["--add-dir", str(t.lane_dir(s.key) if s.kind == "lane" else t.root)]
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
    # v1's module function (defaults + [env], JJ_CONFIG dropped under v55), not the Team.session_env
    # method applied below: the names match. The additions below can bring JJ_CONFIG back, so under v55
    # it is dropped again once they are all in.
    v55 = v1.land_v55(t)
    env = {k: t.expand(v) for k, v in v1.session_env(t).items()}
    env.update({
        "TMPDIR": f"{t.scratchpad(s.key)}/", "CLAUDE_CODE_TMPDIR": str(t.scratchpad(s.key)),
        "GIT_AUTHOR_NAME": display, "GIT_COMMITTER_NAME": display,
        "CODETEAM_SESSION": s.key, "CODETEAM_HOME": str(CT_HOME), "CODETEAM_MANIFEST": t.manifest,
        **self.ctx_env(s.key, model),
        # v2: hooks that call codeteam (say, compact-now) reach codeteam2 instead.
        "CODETEAM_RUNTIME": "herdr", "CODETEAM_BIN": str(CODETEAM2),
        # herdr: the launcher execs claude, but say which agent this is anyway.
        "HERDR_AGENT": "claude",
    })
    # The task list goes in before the [v2.session_env] overlay, so a session's "" there removes it; off adds nothing,
    # and the script unsets an inherited value whenever the env carries none.
    env.update(task_list_env(self.cfg, self.product, s.key, s.kind, t))
    for k, v in self.session_env(s.key).items():
        if v == "":
            env.pop(k, None)
        else:
            env[k] = t.expand(v)
    if self.retry_watchdog:
        # Claude Code's unattended retry mode waits out 429/529 errors and usage limits itself
        # (v1 typed a resume line after a backoff instead).
        env["CLAUDE_CODE_RETRY_WATCHDOG"] = "1"
    if s.kind == "lane":
        r = team["lanes"][s.key]
        env["CODETEAM_ZONE"] = r.get("path", "")
        if r.get("test"):
            env["ZONE_TEST"] = r["test"]
        if r.get("owns"):
            env["CODETEAM_OWNS"] = ":".join(r["owns"])
        env["CODETEAM_SWT"] = str(v1.lane_wt(t, s.key, r))
        # zone-tool ledger writes here whatever the cwd: the folder the patrol, sweep and push-up read (D481).
        env["CODETEAM_LEDGER_ROOT"] = str(v1.lane_ledger_dir(t, s.key, r))
        if not t.lab:
            env["CODETEAM_EXCHANGE"] = str(t.ex_wt())
    # GNU make reads MAKEFILES before the repo's Makefile, so zone-test-one, zone-check and warm work in every
    # tree of the repo, the work order trees of the orchestrator and staff included (Orc-Tessera #3953,
    # 2026-11-12: an orc lead's tree had no zone targets). It turns no guard on: CODETEAM_SWT above does that.
    env["MAKEFILES"] = str(CT_HOME / "zone" / "zone.mk")
    if v55:
        env.pop("JJ_CONFIG", None)
    lines = ["#!/bin/bash -l", f"# codeteam v2 launch script for {display} (written by codeteam2; do not edit)",
             f"cd {shlex.quote(str(cwd))} || {{ echo 'missing {cwd}'; exit 1; }}",
             "[ \"$(cat .claude/.gitignore 2>/dev/null)\" = '*' ] && rm -f .claude/settings.local.json",
             f"mkdir -p {shlex.quote(str(t.scratchpad(s.key)))} {shlex.quote(str(t.ledger(s.key) / 'memory' / 'auto'))}"]
    lines += [f"export {k}={shlex.quote(str(v))}" for k, v in env.items()]
    # The Mac's own ssh agent, not herdr's forward of an attached terminal's, which dies when no terminal is
    # attached; and git over ssh never waits at a prompt (2026-11-04: loops and pushes hung at a passphrase).
    lines += ['case "${SSH_AUTH_SOCK:-}" in *herdr*|"") s=$(launchctl getenv SSH_AUTH_SOCK 2>/dev/null); '
              '[ -n "$s" ] && export SSH_AUTH_SOCK="$s";; esac',
              "export GIT_SSH_COMMAND='/usr/bin/timeout 300 ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 "
              "-o ServerAliveCountMax=4 -o BatchMode=yes'"]
    # v1's head first: under [land] v55 the jj wrapper folder, then codeteam's bin, whose swift, cargo and
    # xcodebuild go through codeteam-slot to the build queue (a `dev` slot job; zone/docs/INTERFACE.md).
    # The script runs in a herdr pane's shell (the scheduler types `bash <script>` there), which may carry an inherited
    # task list, so a session given none unsets it.
    # Under v55 an inherited JJ_CONFIG is unset after it, so only the jj wrapper sets it (SPEC v5.5 §11).
    lines.append(f'export PATH="{":".join(v1.session_path_head(t))}:{V2_DIR}/bin:/opt/homebrew/bin:$HOME/.local/bin:$PATH"')
    lines += task_list_unset(env)
    if v55:
        lines.append("unset JJ_CONFIG")
    lines.append("exec " + " ".join(shlex.quote(x) for x in [v1.CLAUDE_BIN, *flags]))
    path = self.dir / "launch" / f"{s.key}.sh"
    path.write_text("\n".join(lines) + "\n")
    path.chmod(0o755)
    return path, sid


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
