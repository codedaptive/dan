"""bin/codeteam-land's CLI run inside the test's own process, for the integration tests that drive it command by
command: each call gets the command's own environment, exit code, stdout and stderr, without a new interpreter and a
new load of the script (with its launchctl probe) per call. Output a child process writes itself is not captured."""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

LAND = Path(__file__).resolve().parents[2] / "bin" / "codeteam-land"


def land_runner(name: str, manifest: Path,
                env_for: Callable[[str | None], dict[str, str]]) -> Callable[..., subprocess.CompletedProcess]:
    """Load codeteam-land once as module name under env_for(None), and return land(*args, session=None), which runs
    `codeteam-land <manifest> args` under env_for(session) and answers as the command would: a string exit is printed
    to stderr with exit code 1."""
    loader = importlib.machinery.SourceFileLoader(name, str(LAND))
    cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    sys.modules[name] = cl
    with patch.dict(os.environ, env_for(None), clear=True):
        loader.exec_module(cl)

    def land(*args, session=None):
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with patch.dict(os.environ, env_for(session), clear=True), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                cl.main([str(manifest), *args])
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
                if not isinstance(exc.code, (int, type(None))):
                    print(exc.code, file=sys.stderr)
        return subprocess.CompletedProcess([str(LAND), str(manifest), *args], code, out.getvalue(), err.getvalue())
    return land
