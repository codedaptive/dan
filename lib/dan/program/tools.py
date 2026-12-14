"""Look up the local tool and preserve the text command results expected by land."""
import os
import shutil
import subprocess

from dan.model.errors import ProcessError, TextError
from dan.model.files import record_text
from dan.paths import lane


def find_tool(name):
    return lane.find_tool(name, which=shutil.which, local_bin=os.path.expanduser("~/.local/bin"))


def text_command(argv, *, proc, timeout=None):
    """Use inherited input and strict decoding, including universal newlines."""
    try:
        result = proc.run(argv, stdin=None, timeout=timeout)
    except ProcessError as error:
        if isinstance(error.__cause__, (OSError, ValueError)):
            raise error.__cause__ from None
        raise

    try:
        return subprocess.CompletedProcess(argv, result.returncode, record_text(result.stdout, "strict"),
                                           record_text(result.stderr, "strict"))
    except TextError as error:
        raise error.__cause__ from None


def checked_git_dir(tree, *, proc):
    result = text_command(["git", "-C", tree, "rev-parse", "--path-format=absolute", "--git-dir"], proc=proc)
    result.check_returncode()
    return result.stdout.strip()
