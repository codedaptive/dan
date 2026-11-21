"""One git command in a folder: its standard output; a nonzero exit raises."""
import subprocess


def git(*args, cwd="."):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout
