"""build_procs: the build processes working in one worktree, and the tools that count as a build."""
import re

BUILD_TOOLS = ("swift-frontend", "swift-build", "swiftc", "cargo", "rustc", "make", "xctest", "swift-test",
               "xcodebuild", "ccjin", "ccwuji", "ccting", "cctao", "codeteam-land", "git", "pytest")
_WORD = r"(?<![\w.-])(?:{})(?![\w.-])"
TOOL = re.compile(_WORD.format("|".join(map(re.escape, BUILD_TOOLS))))
LAND = re.compile(_WORD.format("codeteam-land"))
JOIN = re.compile(_WORD.format("join"))


def build_procs(ps: dict, worktree: str) -> list[dict]:
    """Tool processes in or below the worktree, or naming its whole path in their args."""
    path = str(worktree)
    found = re.compile(r"(?<![\w./-])" + re.escape(path) + r"(?=[/\s]|$)")
    result = []
    for pid, p in ps.items():
        cwd = p.get("cwd") or ""
        in_tree = cwd == path or cwd.startswith(path + "/")
        if (in_tree or (path in p["args"] and found.search(p["args"]))) and TOOL.search(p["args"]):
            result.append({"pid": pid, **p})
    return result
