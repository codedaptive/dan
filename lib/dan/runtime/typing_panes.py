from __future__ import annotations

from .resources import Resources


class TypingPanes(Resources):
    def owned_pane(self, t, team, n, e) -> str | None:
        """The tmux pane id (e.g. "%3") of session n's tab when the recorded claude owns it, else None. Owned: the
        session takes keys (not typed_off), its tab is a live window in the codeteam tmux server, the recorded pid is
        alive with its recorded start time (owner_matches), and the pane's process is e["pid"] or shares its process
        group. The pane id and pane pid come from one display-message call, so the pane checked is the pane typed into.
        A Terminal-only tab is never owned. A probe that fails (tmux list-windows or display-message, or ps for a live
        pid) raises RuntimeError naming the command and what it returned: a failed probe is not a "not owned"."""
        if self.typed_off(t, n):
            return None
        tabs = self.live_tabs()
        tab = self.tab_of(t, team, n)
        if tab not in tabs or not self._rt().owner_matches(e):
            return None
        r = self.tmux("display-message", "-p", "-t", tabs[tab], "#{pane_id} #{pane_pid}")
        fields = r.stdout.split()
        if r.returncode != 0 or len(fields) != 2 or not fields[1].isdigit():
            raise RuntimeError(
                f"tmux display-message -t {tabs[tab]}: exit {r.returncode}, stdout {r.stdout.strip()!r}, "
                f"stderr {r.stderr.strip()!r}"
            )
        pane, pane_pid = fields[0], int(fields[1])
        pid = int(e["pid"])
        if pane_pid == pid:
            return pane
        group = self._pgid(pid)
        return pane if group is not None and group == self._pgid(pane_pid) else None

    def _pgid(self, pid: int) -> int | None:
        """The process group id of pid, or None when the process is gone. A ps failure for a live pid raises
        RuntimeError."""
        try:
            p = self.ports.run(["ps", "-o", "pgid=", "-p", str(pid)], capture_output=True, text=True)
        except OSError as ex:
            raise RuntimeError(f"ps -o pgid= -p {pid}: {ex}") from ex
        out = p.stdout.strip()
        if p.returncode == 0 and out.isdigit():
            return int(out)
        if not self._rt().alive(pid):
            return None
        raise RuntimeError(f"ps -o pgid= -p {pid}: exit {p.returncode}, stdout {out!r}, stderr {p.stderr.strip()!r}")

    def type_checked(self, t, team, n, e, line, *, stop) -> bool:
        """Type line, then Enter, into session n's pane only when owned_pane finds the recorded claude owns it; an
        empty line sends Enter alone. True once typed. stop marks a stop key (/exit and its Enter); a message is any other line.
        Not owned: a message to a session recorded before identities were (its entry has no "birth") is typed anyway
        through type_into, with a log line; otherwise nothing is typed, "unknown owner: <pid>" goes into e and the
        registry entry of the same launch, and False is returned. Orc and the designer get nothing and no record.
        A probe that fails (owned_pane's, or type_into's tab lookup) types nothing: "owner probe failed: <what failed>"
        is recorded the same way and False is returned.
        Takes the registry lock only when it records a refusal: never call it while holding registry_txn."""
        try:
            return self._type_if_owned(t, team, n, e, line, stop)
        except RuntimeError as ex:
            self._record_probe(t, n, e, "owner_probe_failed", f"owner probe failed: {ex}")
            return False

    def _type_if_owned(self, t, team, n, e, line, stop) -> bool:
        pane = self.owned_pane(t, team, n, e)
        if pane:
            if line:
                self.tmux("send-keys", "-t", pane, "-l", line)
                self.ports.clock.sleep(0.5)
            self.tmux("send-keys", "-t", pane, "Enter")
            return True
        if self.typed_off(t, n):
            return False
        if not stop and "birth" not in e:
            self.say_line(f"{n}: no recorded identity; typed anyway")
            return self.type_into(t, team, n, line)
        self._record_probe(t, n, e, "unknown_owner", f"unknown owner: {e.get('pid')}")
        return False

    def _record_probe(self, t, n, e, key, what):
        """Stamp what into e[key] and the registry entry of the same launch, and say it."""
        text = f"{self.local_now().strftime('%Y-%m-%d %H:%M:%S')} {what}"
        e[key] = text
        with self.registry_txn(t) as reg:
            if n in reg and reg[n].get("launched_at") == e.get("launched_at"):
                reg[n][key] = text
        self.say_line(f"{n}: {what}")

    def type_into(self, t, team, n, line):
        """Type one line into a session's tab or Terminal window, then Enter.
        Orc and the designer are never typed into; the user types there."""
        if self.typed_off(t, n):
            return False
        tab = self.tab_of(t, team, n)
        tabs = self.live_tabs()
        if tab in tabs:
            self.tmux("send-keys", "-t", tabs[tab], "-l", line)
            self.ports.clock.sleep(0.5)
            self.tmux("send-keys", "-t", tabs[tab], "Enter")
            return True
        esc = line.replace("\\", "\\\\").replace('"', '\\"')
        return self.osa(f'''tell application "{self.TERMINAL_APP}"
        repeat with w in windows
            repeat with x in tabs of w
                if custom title of x is "{tab}" or custom title of x ends with " {tab}" then do script "{esc}" in x
            end repeat
        end repeat
    end tell''')

    @staticmethod
    def typed_off(t, n):
        """Orc and the designer are the user's own sessions: nothing types into them."""
        return n == "orc" or t.assistants.get(n, {}).get("role") == "designer"
