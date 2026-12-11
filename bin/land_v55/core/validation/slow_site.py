# slow_site: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def slow_site(path, line, what):
    """A site's identity from one survey to the next: a named function by file and name (an edit above it moves its
    line); an expression or a closure by file, line and text."""
    return (path, what) if "'" in what else (path, line, what)
