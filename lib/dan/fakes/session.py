"""The session command interface backed by the in-memory process table."""

import errno
import os
from types import SimpleNamespace

from dan.fakes.proc import FakeProc
from dan.model.errors import ProcessError


class FakeOwnedSpawn:
    def __init__(self, proc: FakeProc, stderr):
        self.proc = proc
        self.stderr = stderr

    def __call__(self, cmd, exit_status):
        try:
            pid = self.proc.start_job(cmd, stream=False)
        except ProcessError:
            self.stderr().write(f"codeteam-own: {cmd[0]}: {os.strerror(errno.ENOENT)}\n")
            return 127
        return exit_status(pid)


class CommandFailed(Exception):
    def __init__(self, cmd, result):
        super().__init__(cmd, result.returncode)
        self.cmd = cmd
        self.returncode = result.returncode
        self.output = self.stdout = result.stdout
        self.stderr = result.stderr


class FakeCommand:
    def __init__(self, proc: FakeProc):
        self.proc = proc

    def __call__(
        self, argv, *, capture_output=False, check=False, text=False, errors=None, cwd=None, env=None, shell=False
    ):
        words = ["/bin/sh", "-c", argv] if shell else list(map(str, argv))
        try:
            raw = self.proc.run(words, cwd=str(cwd) if cwd is not None else None, env=env)
        except ProcessError as error:
            raise FileNotFoundError(words[0]) from error

        def output(data):
            if not capture_output:
                return None
            if text or errors:
                return data.decode(errors=errors or "strict").replace("\r\n", "\n").replace("\r", "\n")
            return data

        result = SimpleNamespace(
            args=argv, returncode=raw.returncode, stdout=output(raw.stdout), stderr=output(raw.stderr)
        )
        if check and raw.returncode:
            raise CommandFailed(argv, result)
        return result
