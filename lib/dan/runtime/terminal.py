from __future__ import annotations

import sys
from pathlib import Path

from dan.manifest import reader

from .resources import Resources


class Terminal(Resources):
    def open_terminal(self, cmd: str, profile: str, script: Path = None, title: str = ""):
        """A new Terminal window running `cmd`, in the given profile.
        Falls back to a plain window if Terminal cannot be scripted."""
        if profile:
            ok = self.osa(f'''tell application "{self.TERMINAL_APP}"
            set t to do script "{cmd}"
            set current settings of t to settings set "{profile}"
            {f'set custom title of t to "{title}"' if title else ""}
            activate
        end tell''')
            if ok:
                return
            self.warn(f"Terminal could not be scripted for profile {profile}; opening a plain window")
        if script is None:
            self.osa(f'tell application "{self.TERMINAL_APP}" to do script "{cmd}"')
            return
        self.ports.proc.spawn_detached(["open", "-a", self.TERMINAL_APP, str(script)])

    def osa(self, script) -> bool:
        return self.ports.run(["osascript", "-e", script], capture_output=True).returncode == 0

    def reserve_terminal_launch_slot(self, stamp: Path = None):
        """LIFTED: block until enough time has passed since the last launch,
        then claim the next slot. The lock is held while sleeping so pacing
        stays monotonic across concurrent callers.

        Adapted: the orchestrator wakes lanes one command at a time, so the
        last launch time is also kept in a stamp file under an flock, which
        paces launches across separate codeteam processes."""
        with self._terminal_launch_lock:
            if stamp is None:
                wait = self.TERMINAL_LAUNCH_MIN_INTERVAL_SECONDS - (
                    self.ports.clock.monotonic() - self._last_terminal_launch
                )
                if self._last_terminal_launch and wait > 0:
                    self.ports.clock.sleep(wait)
                self._last_terminal_launch = self.ports.clock.monotonic()
                return

            self.ports.files.ensure_folder(stamp.parent)
            with self.locked(stamp) as token:
                try:
                    last = float(self.ports.files.read_text(stamp).strip() or 0)
                except ValueError:
                    last = 0.0
                wait = self.TERMINAL_LAUNCH_MIN_INTERVAL_SECONDS - (self.ports.clock.now() - last)
                if wait > 0:
                    self.ports.clock.sleep(wait)
                self.ports.files.write_locked(token, str(self.ports.clock.now()))

    def tmux(self, *a):
        return self.ports.run([self.TMUX, "-L", self.TMUX_SOCKET, *a], capture_output=True, text=True)

    def tmux_add(self, session, tab, script):
        """Run the launch script as a tab named `tab` in tmux session `session`. With no tmux server, Terminal starts it
        when it can (terminal_start.py says why); otherwise the server starts detached."""
        cmd = f"/bin/bash -l '{script}'"
        from .terminal_start import tmux_terminal_start

        if self.tmux("has-session", "-t", f"={session}").returncode == 0:
            r = self.tmux("new-window", "-d", "-t", f"={session}:", "-n", tab, cmd)
        else:
            r = tmux_terminal_start(
                session,
                tab,
                cmd,
                clock=self.ports.clock,
                platform=self.ports.platform,
                disabled=bool(self.ports.env.get("CODETEAM_NO_TERMINAL")),
                tmux=self.tmux,
                osa=self.osa,
                warn=self.warn,
                tmux_bin=self.TMUX,
                socket=self.TMUX_SOCKET,
                terminal_app=self.TERMINAL_APP,
                wait_s=self.TMUX_START_WAIT_S,
            )
            if r is not None:
                self.tmux_setup()
        if r is None:
            r = self.tmux("new-session", "-d", "-s", session, "-n", tab, "-x", "220", "-y", "60", cmd)
            if r.returncode == 0:
                self.tmux_setup()
        if r.returncode:
            sys.exit(f"tmux could not start {tab} in {session}: {r.stderr.strip()}")
        # Keep the tab named after the session, whatever title the program sets.
        self.tmux("set-option", "-w", "-t", f"={session}:{tab}", "automatic-rename", "off")
        self.tmux("set-option", "-w", "-t", f"={session}:{tab}", "allow-rename", "off")

    def tmux_attached(self, session) -> bool:
        return bool(self.tmux("list-clients", "-t", f"={session}").stdout.strip())

    def tmux_setup(self):
        """Server-wide: clickable tabs and scrolling, and a mouse selection (or Enter
        in copy mode) copies to the macOS clipboard, so text copies like any window."""
        self.tmux("set-option", "-g", "mouse", "on")
        for table in ("copy-mode", "copy-mode-vi"):
            self.tmux("bind-key", "-T", table, "MouseDragEnd1Pane", "send-keys", "-X", "copy-pipe-and-cancel", "pbcopy")
            self.tmux("bind-key", "-T", table, "Enter", "send-keys", "-X", "copy-pipe-and-cancel", "pbcopy")

    def window_for(self, t, team, name):
        """(tmux session, profile) for a session listed in windows.toml, else None."""
        if not self.ports.files.exists(self.WINDOWS_FILE):
            return None
        keys = {f"{t.product}:{name}"}
        if name in team["lanes"]:
            keys.add(f"{t.product}:lanes")
        for w in reader.loads(self.ports.files.read_text(self.WINDOWS_FILE)).get("window", []):
            if keys & set(w.get("members", [])):
                return w["name"], w.get("profile", "")
        return None

    def windows_mode(self):
        """windows.toml `mode`: "terminal" (a Terminal window per session, in its
        group's profile) or "tmux" (a tab per session in its group's tmux session)."""
        if not self.ports.files.exists(self.WINDOWS_FILE):
            return "tmux"
        return reader.loads(self.ports.files.read_text(self.WINDOWS_FILE)).get("mode", "tmux")
