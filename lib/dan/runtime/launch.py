from __future__ import annotations

import sys

from dan.manifest.seat_display import seat_display
from dan.model.model_refused import ModelRefused

from .director_includes import director_includes
from .resources import Resources
from .team import Team
from .trust import Trust


class Launch(Resources):
    def cmd_launch(self, t: Team, args):
        team = self.load_team(t)
        if not args.dry_run and t.m.get("trust", True):
            approved, withheld, lines = director_includes(self.ports.files, t)
            for line in lines:
                self.say_line(line)
            if approved or withheld:
                Trust.trust_folders(self, approved + withheld, includes=approved, withheld=withheld)
        refused = []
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
            reg_e = self.load_json(self.registry_file(t), {}).get(n, {})
            if reg_e.get("state") == "awake" and self._rt().alive(reg_e.get("pid")):
                self.say_line(f"{display}: already running (pid {reg_e.get('pid')})")
                continue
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
            recover = had and not resume
            rotate = recover and not args.dry_run
            launch_sid = str(self.ports.clock.new_sid()) if rotate else sid
            try:
                script = self.write_launch_script(
                    t, n, cwd, display, agent, role, mode, model, launch_sid, resume, recover=recover
                )
            except ModelRefused as error:
                self.say_line(str(error))
                refused.append(n)
                continue
            if rotate:
                sessions[n].setdefault("previous", []).append(sid)
                sessions[n]["id"] = launch_sid
                self.save_json(t.sessions_file, sessions)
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

        if refused:
            sys.exit(f"Launch refused for: {', '.join(refused)}")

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
        return (
            self.lane_cwd(t, name, r),
            seat_display(t.m, name, team["lanes"]),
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
