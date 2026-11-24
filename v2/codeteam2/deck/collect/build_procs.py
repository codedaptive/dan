"""build_procs: the build processes working in one worktree, and the tools that count as a build."""
import re

# The tools whose processes count as a build; bin/land_v55/session/watch_agent/build_running.py keeps its own
# list for watch-agent. A transcript can be silent for many minutes while one of them works (a gated xcodebuild).
BUILD_TOOLS = ("swift-frontend", "swift-build", "swiftc", "cargo", "rustc", "make", "xctest", "swift-test",
               "xcodebuild")


def build_procs(ps, worktree):
    """The processes whose args hold the worktree path as a whole path (not a prefix of a longer name /a/wt2, not
    the tail of a longer path /x/a/wt) and hold the name of one of BUILD_TOOLS anywhere in their args (as
    bin/land_v55/session/watch_agent/build_running.py does): a `tail -f` of a log in the worktree is not a build."""
    path = str(worktree)
    found = re.compile(r"(?<![\w./-])" + re.escape(path) + r"(?=[/\s]|$)")
    # A plain substring test first: with hundreds of processes and dozens of worktrees the regex runs only on
    # the few args that hold the path at all.
    return [{"pid": pid, **p} for pid, p in ps.items() if path in p["args"] and found.search(p["args"])
            and any(t in p["args"] for t in BUILD_TOOLS)]
