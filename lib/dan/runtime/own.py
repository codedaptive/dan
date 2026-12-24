from __future__ import annotations

import os
import re

from dan.paths.program_name import program_name

from .resources import Resources


class Own(Resources):
    def command(self, argv: list[str]) -> list[str]:
        """Pin bare ssh in an admitted command without changing the caller's argv."""
        cmd = list(argv)
        program = 2 if cmd[0] == "/usr/bin/timeout" else 0
        if cmd[program] == "ssh":
            cmd[program] = self.SSH
        return cmd

    def exit_status(self, pid: int) -> int:
        """Wait for the spawned command and return its exit status, or 128 plus the signal number if it was signalled; a
        wait a forwarded signal interrupts is waited again."""
        while True:
            try:
                _, status = self.ports.waitpid(pid, 0)
                break
            except InterruptedError:
                continue
        code = os.waitstatus_to_exitcode(status)
        return code if code >= 0 else 128 - code

    def main(self, argv: list[str]) -> int:
        if name := self.refused(argv):
            self.ports.stderr().write(
                f"{program_name('codeteam-own')}: refused {name}: only ssh or /usr/bin/ssh, alone or under "
                "/usr/bin/timeout <n>, may be started\n"
            )
            return 2
        cmd = self.command(argv)
        return self.ports.spawn_owned(cmd, self.exit_status)

    def refused(self, argv: list[str]) -> str | None:
        """Name what is refused (the program, or what is wrong with the command), or None for ssh with an optional
        fixed-form /usr/bin/timeout."""
        if not argv:
            return "no command"
        program = argv[0]
        if program == "/usr/bin/timeout":
            if len(argv) < 3:
                return "/usr/bin/timeout (no command)"
            if re.fullmatch(r"\d+(\.\d+)?[smhd]?", argv[1]) is None:
                return "/usr/bin/timeout (invalid duration)"
            program = argv[2]
        if program in ("ssh", self.SSH):
            return None
        return program or "empty program"
