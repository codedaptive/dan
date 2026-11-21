import os


def herdr_bin():
    return os.environ.get("HERDR_BIN_PATH") or "/opt/homebrew/bin/herdr"
