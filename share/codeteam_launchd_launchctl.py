"""_launchctl: one launchctl call, its output captured as text, for codeteam_launchd._launchctl."""

host: object  # a live view of share/codeteam_launchd.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_launchd's behalf


def _launchctl(argv, run):
    return run(argv, capture_output=True, text=True)
