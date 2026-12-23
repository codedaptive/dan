from __future__ import annotations

import json
import os
import shlex
import sys
from pathlib import Path

from dan.manifest import launch
from dan.manifest.landing import land_v55

from .resources import Resources
from dan.ports.files import is_file

# Each <cwd>/.claude entry (self.CLAUDE_ENTRIES) by what a change to it needs, in the order the listing's keys take;
# a "none" entry needs nothing and is not listed.
_KINDS = {
    "rules": ("reread", "rules"),
    "skills": ("reread", "skills"),
    "commands": ("reread", "commands"),
    "hooks": ("none", None),
    "agents": ("restart", "agents"),
    "settings.json": ("restart", "settings"),
}


class Scripts(Resources):
    def launch_exports(self, t, name, display, model) -> list[tuple[str, str | None]]:
        """Every variable v1's launch script sets for a seat, in the script's order, as (name, value) with the value
        before the script quotes it (PATH keeps its $HOME and $PATH for the shell); a value of None is an `unset`.
        Session_env's entries come first, expanded. The loop's Team.seat_env takes these, less every PATH, the JJ_CONFIG
        unset and the lane block, as its shared part and adds its own."""
        env = {k: t.expand(v) for k, v in self.session_env(t).items()}
        exports = launch.export_rows(
            env,
            t.scratchpad(name),
            name,
            display,
            self.TOOL_DIR,
            t.manifest,
            model,
            t.effort_of(name),
            t.m.get("gpt_context_tokens"),
            t.compact_window_of(name),
            self.session_path_head(t),
            land_v55(t),
            raw_env=getattr(t, "env", None) or {},
        )
        lanes = self.load_json(t.team_file, {}).get("lanes", {})
        if name in lanes:
            lane = lanes[name]
            exports += launch.lane_exports(lane, t.ex_wt(), self.lane_wt(t, name, lane), self.TOOL_DIR)
        return exports

    @staticmethod
    def launch_flags(t, name, agent, mode, model) -> list[str]:
        """The claude flags a seat starts with that come from its launch target and the manifest: agent, model, effort,
        permission mode, and isolate's two flags, in that order."""
        return launch.flag_words(agent, model, t.effort_of(name), mode, t.isolate)

    def launch_settings(self, t, name, display) -> dict:
        """The settings session `name` (shown as `display`) is started with, through claude's --settings."""
        # The manifest controls compaction and prompt caching. Remote control is a per-display machine setting.
        return launch.launch_settings(
            t.ledger(name),
            t.home,
            self.TOOL_DIR,
            t.compact_window_of(name),
            t.m.get("session_cache_ttl", "1h"),
            self.AUTO_MODE_ENVIRONMENT,
            display in self.ports.env.get("CODETEAM_RC_OFF", "").split(","),
        )

    def write_launch_script(self, t, name, cwd, display, agent, role, mode, model, sid, resume, recover=False) -> Path:
        flags = self.launch_flags(t, name, agent, mode, model)
        flags += ["--settings", json.dumps(self.launch_settings(t, name, display))]
        if self.ports.files.exists(self.MCP_FILE):
            flags += ["--mcp-config", str(self.MCP_FILE)]
        # A lane adds its lane folder (ledger, scratchpad). On a v5.5 team whose zone
        # folder is ready, that is not the folder it starts in (its zone folder);
        # otherwise it starts in its lane folder. The orchestrator and staff read
        # the whole team folder.
        team_lanes = self.load_json(t.team_file, {}).get("lanes", {})
        flags += ["--add-dir", str(t.lane_dir(name) if name in team_lanes else t.root)]
        flags += ["--name", display, "--append-system-prompt-file", str(role)]
        if resume:
            # A resumed session needs a prompt, or it opens and waits for typing.
            flags += [
                "--resume",
                sid,
                f"You have been woken. Run `{t.cmd('watch')} {name} --now`: "
                "it prints the messages waiting in your inbox. Carry out the requests in them, as your role file directs, then end your turn.",
            ]
        elif recover:
            flags += [
                "--session-id",
                sid,
                "You are starting fresh. If you wrote a handoff before, read it first: "
                f"`{self.TOOL_DIR / 'v2' / 'bin' / 'codeteam2'} handoff {t.manifest} --read`. Then run "
                f"`{t.cmd('watch')} {name} --now` and carry out the requests it prints, as your role file directs. "
                f"When the work is done or waiting on others, end your turn.",
            ]
        else:
            flags += ["--session-id", sid, "Start your first task."]
        # shlex.quote: a flag may hold an apostrophe (the autoMode prose does).
        cmd = " ".join(shlex.quote(str(f)) for f in [self.CLAUDE_BIN, *flags])
        exports = self.launch_exports(t, name, display, model)
        manifest_env = len(self.session_env(t))  # launch_exports' first entries, single-quoted whatever their name
        # The scratchpad and auto-memory folders are made after session_env's exports, before TMPDIR points into them.
        env = (
            "".join(f"export {k}='{v}'\n" for k, v in exports[:manifest_env])
            + f"mkdir -p '{t.scratchpad(name)}' '{t.ledger(name) / 'memory' / 'auto'}'\n"
            + "".join(self._line(k, v) for k, v in exports[manifest_env:])
        )
        script = t.home / "launch" / f"{name}.sh"
        # LIFTED (launch_bilby): login shell; stale settings.local.json removed;
        # the window stays open on a non-zero exit so the user can read the error.
        self.ports.files.write_text(
            script,
            "#!/bin/bash -l\n"
            f"cd '{cwd}' || {{ echo 'missing {cwd}'; read -n 1; exit 1; }}\n"
            "# A stale settings.local.json is removed only from a .claude codeteam made.\n"
            "[ \"$(cat .claude/.gitignore 2>/dev/null)\" = '*' ] && rm -f .claude/settings.local.json\n"
            f"{env}"
            "# Record the session's PID (the claude child of this script) for the idle tick.\n"
            f"( sleep 3; {t.cmd('procreg')} {name} --parent $$ >/dev/null 2>&1 ) &\n"
            f"{cmd}\n"
            "EXIT_CODE=$?\n"
            "# 0 = exited; 143 = stopped by `codeteam sleep` (SIGTERM). Both are clean.\n"
            "if [ $EXIT_CODE -ne 0 ] && [ $EXIT_CODE -ne 143 ]; then\n"
            f'  echo "{display} exited with error ($EXIT_CODE). Press any key to close."\n'
            "  read -n 1\n"
            "fi\n",
        )
        self.ports.files.chmod(script, 0o755)
        return script

    @staticmethod
    def _line(key: str, value: str | None) -> str:
        """One launch_exports entry as a script line: None unsets; PATH is double-quoted so the shell expands its $HOME
        and $PATH; ZONE_TEST is a command, so shlex-quoted; every other value single-quoted."""
        if value is None:
            return f"unset {key}\n"
        if key == "PATH":
            return f'export PATH="{value}"\n'
        if key == "ZONE_TEST":
            return f"export ZONE_TEST={shlex.quote(value)}\n"
        return f"export {key}='{value}'\n"

    def write_restart_file(self, t):
        """A file the user double-clicks in Finder to bring the orchestrator back after a
        restart. Terminal opens .command files; it runs the orchestrator in that window."""
        f = t.restart_file()
        self.ports.files.write_text(
            f,
            "#!/bin/bash\n"
            f"# Restarts {t.orc_name()} in this window. Then tell it: bring the team up.\n"
            f"exec '{self.TOOL}' launch '{t.manifest}' orc --here\n",
        )
        self.ports.files.chmod(f, 0o755)

    def seat_files(self, t, team, seats=()) -> dict:
        """{"team": t.product, "seats": {seat: {"reread": {role, rules, skills, commands}, "restart": {agents, settings,
        mcp, env}}}}: per seat (orc, the assistants, the lanes; only `seats` when given), the files it reads, at
        the path it reads them from (<cwd>/.claude links not resolved), grouped by what a change to them needs: a re-read
        of the role, or a restart. commands are re-read: a command loads when it is invoked, not at start. hooks need
        nothing: a hook script runs from the live checkout on each call, and its config is in settings.json, a restart.
        role is empty when the seat's role file is missing. env holds values, not files, as the seat's launch script
        sets them: {"flags", "exports" as [name, value] pairs (null for an unset), "settings": its --settings object}.
        On a v2 team (team/v2/up exists) a seat the loop runs gets the loop's Team.seat_env, whose flags stop before
        --add-dir and include --settings and --mcp-config; every other seat gets v1's launch_flags (stop before --settings,
        no --mcp-config), launch_exports and launch_settings. Exits naming any of `seats` that is not a seat of the team, or
        any .claude entry with no kind."""
        unmapped = [e for e in self.CLAUDE_ENTRIES if e not in _KINDS]
        if unmapped:
            sys.exit(f"seat-files: no kind for .claude entry: {', '.join(unmapped)}")
        names = ["orc", *t.assistants, *team["lanes"]]
        unknown = [s for s in seats if s not in names]
        if unknown:
            sys.exit(f"not a seat of {t.product}: {', '.join(unknown)}")
        v2team = (
            self.ports.open_team(t.manifest)
            if self.ports.files.exists(t.home / "v2" / "up")
            else None
        )
        out = {}
        for name in seats or names:
            cwd, display, agent, role, mode, model = self.launch_target(t, team, name)
            claude = cwd / ".claude"
            groups = {"reread": {"role": [str(role)] if is_file(self.ports.files, role) else []}, "restart": {}}
            for entry, (group, kind) in _KINDS.items():
                if group != "none" and entry in self.CLAUDE_ENTRIES:
                    path = claude / entry
                    groups[group][kind] = (
                        ([str(path)] if is_file(self.ports.files, path) else []) if kind == "settings" else self._files(path)
                    )
            groups["restart"]["mcp"] = [str(self.MCP_FILE)] if self.ports.files.exists(self.MCP_FILE) else []
            groups["restart"]["env"] = self._env(t, v2team, name, display, agent, mode, model)
            out[name] = groups
        return {"team": t.product, "seats": out}

    def _env(self, t, v2team, name, display, agent, mode, model) -> dict:
        """The seat's env: the loop's seat_env when v2team (the loop's Team, or None) runs the seat, else v1's."""
        session = v2team.session(name) if v2team else None
        if session and session.key == name:
            return v2team.seat_env(session)
        return {
            "flags": self.launch_flags(t, name, agent, mode, model),
            "exports": [[k, v] for k, v in self.launch_exports(t, name, display, model)],
            "settings": self.launch_settings(t, name, display),
        }

    def _files(self, folder: Path) -> list[str]:
        """Every regular file under folder, through its links, as folder/<relative path>; dot names skipped."""
        found = []
        for dirpath, dirnames, filenames in self.ports.walk(folder, followlinks=True):
            dirnames[:] = [d for d in dirnames if not d.startswith(".")]
            found += [
                str(Path(dirpath) / f)
                for f in filenames
                if not f.startswith(".") and is_file(self.ports.files, os.path.join(dirpath, f))
            ]
        return sorted(found)

    def session_env(self, t) -> dict[str, str]:
        """The environment a session exports: SESSION_ENV_DEFAULTS overridden by the manifest's [env], values
        unexpanded (the caller expands). Under v5.5 JJ_CONFIG is dropped: a manifest's JJ_CONFIG is never handed
        to a session."""
        return launch.session_variables(self.SESSION_ENV_DEFAULTS, t.env, land_v55(t))

    def session_path_head(self, t) -> list[str]:
        """The folders a session's PATH starts with: codeteam's bin, for every team."""
        return [f"{self.TOOL_DIR}/bin"]
