import os
import sys


def named_user(user):
    import pwd
    try:
        return pwd.getpwnam(user).pw_dir
    except (KeyError, ValueError):
        return None


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    from pathlib import Path
    from dan.adapters.clock import SystemClock
    from dan.adapters.files import LocalFiles
    from dan.hooks.metrics import capture
    from dan.paths.statusline_metrics_dir import statusline_metrics_dir

    folder = str(statusline_metrics_dir(Path.home(), os.environ, named_user))
    print(capture(sys.stdin, LocalFiles(), SystemClock(), folder, os.getcwd()))
