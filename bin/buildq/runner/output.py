def output(*cmd: str) -> str:
    """A command's stdout. subprocess is imported here and in the start path, not at the top: it is the slowest
    import, and a runner's first decision (is the job it adopted still alive?) needs none of it."""
    import subprocess
    return subprocess.run(cmd, capture_output=True, text=True).stdout
