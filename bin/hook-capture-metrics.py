import os
import pwd
import sys
from pathlib import Path


def _home_of(user):
    try:
        return pwd.getpwnam(user).pw_dir
    except KeyError:
        return None


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    from dan.adapters.clock import SystemClock
    from dan.adapters.files import LocalFiles
    from dan.hooks.metrics import capture
    from dan.paths.metrics_dir import metrics_dir

    folder = metrics_dir(os.environ, Path.home(), _home_of)
    print(capture(sys.stdin, LocalFiles(), SystemClock(), folder, os.getcwd()))
