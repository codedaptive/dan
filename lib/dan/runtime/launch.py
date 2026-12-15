from __future__ import annotations

import sys

from .resources import Resources
from .team import Team


class Launch(Resources):
    def cmd_launch(self, t: Team, args):
        team = self.load_team(t)
        # Every launch starts from the current role templates.
        self.render_roles(t, team)
        sessions = self.load_json(t.sessions_file, {})
        targets = args.targets or ["all"]
        if "all" in targets:
            targets = [*t.staff(), *team["lanes"]]
        if "staff" in targets:
            targets = t.staff()
        for n in targets:
            if n in t.assistants and not t.managed(n):
                sys.exit(f"{n} is external: it runs its own session. Its role file is {t.home / 'roles' / (n + '.md')}")
        for n in targets:
            if n != "orc" and n not in team["lanes"] and n not in t.assistants:
                sys.exit(
                    f"unknown target '{n}'. Assistants: {', '.join(t.assistants)}. Lanes: {', '.join(team['lanes'])}"
                )
        if args.here and len(targets) != 1:
            sys.exit("--here runs exactly one session")
        for n in targets:
            cwd, display, agent, role, mode, model = self.launch_target(t, team, n)
            sid = sessions[n]["id"]
            if self.session_live(sid):
                self.say_line(f"{display}: already running")
                continue
            # The registry's recorded process counts too: a session started
            # fresh carries an id sessions.json may not hold.
            reg_e = self.load_json(self.registry_file(t), {}).get(n, {})
            if reg_e.get("state") == "awake" and self._rt().alive(reg_e.get("pid")):
                self.say_line(f"{display}: already running (pid {reg_e.get('pid')})")
                continue
            # A session started seconds ago may not show as a process yet.
            started = t.home / "launch" / f"{n}.started"
            if (
                self.ports.files.exists(started)
                and self.ports.clock.now() - self.ports.files.info(started).mtime < 120
                and not args.dry_run
            ):
                self.say_line(f"{display}: started less than two minutes ago; left alone")
                continue
            if n in team["lanes"] and not args.dry_run:
                self.say_zone_fallback(t, n, team["lanes"][n])
            had = self.transcript_exists(sid)
            resume = self.resume_here(display, cwd, sid, args.resume, had)
            if had and not resume and not args.dry_run:
                # Fresh by default: a new session reads its role, guide and handoff
                # instead of reloading a long history.
                sessions[n].setdefault("previous", []).append(sid)
                sid = str(self.ports.clock.new_sid())
                sessions[n]["id"] = sid
                self.save_json(t.sessions_file, sessions)
            script = self.write_launch_script(
                t, n, cwd, display, agent, role, mode, model, sid, resume, recover=had and not resume
            )
            how = "resume" if resume else ("fresh" if had else "new")
            group = self.window_for(t, team, n)
            profile = t.profile_of(n)
            if group and self.windows_mode() == "terminal":
                profile, group = group[1] or profile, None
            if args.dry_run:
                where = f" in tmux {group[0]} ({group[1]})" if group else (f" in {profile}" if profile else "")
                self.say_line(f"{display}: would launch ({how}) {script}{where}")
                continue
            if group:
                gname, gprofile = group
                self.tmux_add(gname, display, script)
                self.ports.touch(started)
                if args.here:
                    if gprofile:
                        self.osa(
                            f'tell application "{self.TERMINAL_APP}" to set current settings of selected tab of '
                            f'front window to settings set "{gprofile}"'
                        )
                    self.say_line(f"{display}: started in tmux {gname}; attaching here")
                    self.ports.replace_process(
                        self.TMUX, [self.TMUX, "-L", self.TMUX_SOCKET, "attach", "-t", f"={gname}"]
                    )
                if not self.tmux_attached(gname) and not self.ports.env.get("CODETEAM_NO_TERMINAL"):
                    self.reserve_terminal_launch_slot(t.home / "launch" / "last-launch")
                    self.open_terminal(f"exec '{self.TMUX}' -L {self.TMUX_SOCKET} attach -t '={gname}'", gprofile)
                self.say_line(f"{display}: launched ({how}) as a tab in {gname}")
                continue
            if args.here:
                # Run in this window (the double-clicked restart file).
                self.ports.touch(started)
                if profile:
                    self.osa(
                        f'tell application "{self.TERMINAL_APP}" to set current settings of selected tab of '
                        f'front window to settings set "{profile}"'
                    )
                self.say_line(f"{display}: starting here ({how})")
                self.ports.replace_process("/bin/bash", ["/bin/bash", "-l", str(script)])
            self.reserve_terminal_launch_slot(t.home / "launch" / "last-launch")
            self.open_terminal(f"/bin/bash -l '{script}'; exit", profile, script, title=display)
            self.ports.touch(started)
            self.say_line(f"{display}: launched ({how})" + (f" in {profile}" if profile else ""))

    def launch_target(self, t, team, name):
        """-> (cwd, display name, agent, role file, permission mode, model)"""
        roles = t.home / "roles"
        if name == "orc":
            return (t.repo, t.orc_name(), t.orc_agent, roles / "orc.md", t.orc_permission_mode, t.orc_model)
        if name in t.assistants:
            a = t.assistants[name]
            return (
                t.assistant_cwd(name),
                name,
                a.get("agent", ""),
                roles / f"{name}.md",
                a.get("permission_mode", t.lane_permission_mode),
                a.get("model", self.docs_model(t) if a.get("agent") == "docs" else t.model),
            )
        r = team["lanes"][name]
        # The lane session is its class's coder: it writes the code and uses subagents.
        return (
            self.lane_cwd(t, name, r),
            self.coord_name(name),
            t.lane_class_of(name)[2],
            roles / f"{name}.md",
            t.lane_permission_mode,
            t.lane_class_of(name)[0],
        )

    def resume_here(self, display, cwd, sid, asked, had) -> bool:
        """Whether a launch resumes sid: asked, and its transcript is under the launch folder. A resume asked for a
        transcript that is only elsewhere says it starts fresh from the handoff."""
        resume = bool(asked) and self.transcript_here(cwd, sid)
        if asked and had and not resume:
            self.say_line(f"{display}: no transcript for {sid} under {cwd}; starting fresh from the handoff")
        return resume

    def say_zone_fallback(self, t, name, rec) -> None:
        """When lane `name` (manifest record `rec`) starts in its lane folder because its zone folder is not ready
        (zone_fallback), print `lane <name>: zone folder <zone> is not ready; the session starts in <lane folder> instead`
        on stderr; else print nothing. cmd_launch calls it when it launches a session, and the v2 loop
        (team_write_launch_script.py) is to call it too, so the wording lives here only."""
        fallback = self.zone_fallback(t, name, rec)
        if fallback:
            print(
                f"lane {name}: zone folder {fallback[0]} is not ready; the session starts in {fallback[1]} instead",
                file=self.ports.stderr(),
            )

    def session_live(self, sid) -> bool:
        return self.ports.run(["pgrep", "-f", sid], capture_output=True).returncode == 0

    def transcript_exists(self, sid) -> bool:
        return any(self.ports.files.glob(self.home() / ".claude" / "projects", f"*/{sid}.jsonl"))

    def transcript_here(self, cwd, sid) -> bool:
        """Whether sid's transcript is in the launch folder's own project: Claude Code keys transcripts by launch folder
        (transcript_of's rule), keyed by the real path as the registry keys it."""
        return self.ports.files.exists(self.transcript_of(self.ports.files.realpath(cwd), sid))
