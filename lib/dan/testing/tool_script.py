"""External commands used by the disposable program team. Executed from its private PATH."""
import os
import sys

EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


def git(args):
    """An unborn main, an optional empty tree revision, or one tracked file for the hooks."""
    if args[:1] == ["-C"]:
        try:
            os.chdir(args[1])
        except OSError:
            return 128
        args = args[2:]
    root = os.getcwd()
    if not os.path.exists(".git") and os.path.basename(root) != ".git":
        return 128
    common = os.path.abspath(".git")
    if os.path.isfile(".git"):
        with open(".git") as link:
            common = link.read().strip()
    verb, *words = args
    if verb == "rev-parse":
        if "--show-toplevel" in words:
            print(root)
        elif "--git-common-dir" in words or "--git-dir" in words:
            print(common)
        elif "--git-path" in words:
            print(os.path.join(common, words[-1]))
        elif "--abbrev-ref" in words:
            print("main")
        elif os.path.isfile("tracked") or os.path.isfile(os.path.join(".git/refs", words[-1])):
            print(EMPTY_TREE)
        else:
            return 128
    elif verb == "symbolic-ref":
        branch = "worktree-" + os.path.basename(root) if os.path.isfile(".git") else "main"
        print(("" if "--short" in words else "refs/heads/") + branch)
    elif verb == "worktree":
        if words[0] == "list":
            print(f"worktree {root}\nHEAD {'0' * 40}\nbranch refs/heads/main\n")
        elif words[0] == "add":
            from pathlib import Path
            dest = Path(words[-2])
            dest.mkdir()
            (dest / ".git").write_text(str(common))
            (dest / "tracked").write_bytes(Path("tracked").read_bytes())
        elif words[0] == "remove":
            from pathlib import Path
            dest = Path(words[-1])
            (dest / "tracked").unlink()
            (dest / ".git").unlink()
            dest.rmdir()
    elif verb == "status":
        if os.path.isfile("tracked"):
            with open("tracked") as tracked:
                if tracked.read() != "base":
                    print(" M tracked", end="\0" if "-z" in words else "\n")
        if os.path.isfile("w0.toml") and "--untracked-files=no" not in words:
            print("?? w0.toml")
    elif verb == "log" and os.path.isfile("tracked"):
        email = "bilby@example.org"
        if "-z" in words:
            print("\0".join([EMPTY_TREE, EMPTY_TREE, "", "1", "Test", "base", email, ""]), end="\0")
        else:
            print(email)
    elif verb == "ls-tree" and os.path.isfile(".git/paths"):
        with open(".git/paths", "rb") as paths:
            sys.stdout.buffer.write(paths.read())
    elif verb == "write-tree":
        print(EMPTY_TREE)
    elif verb == "rev-list" and "--count" in words:
        if not os.path.isfile(".git/refs/exchange"):
            return 128
        print(0)
    elif verb == "config":
        return 1
    elif verb not in ("add", "reset", "ls-files", "ls-tree", "for-each-ref", "ls-remote", "log", "branch",
                      "rev-list", "stash", "diff"):
        return 128


def shell_tool(name, args):
    if name == "cat":
        sys.stdout.write(sys.stdin.read())
    elif name == "dirname":
        print(os.path.dirname(args[0]))
    elif name == "mkdir":
        for path in args[1:]:
            os.makedirs(path, exist_ok=True)
    elif name == "date":
        print("2026-01-01T00:00:00Z")
    elif name == "jq":
        import json
        event = json.load(sys.stdin)
        if ".effort.level" in args[-1]:
            print(event.get("effort", {}).get("level", ""))
        else:
            print((event.get("tool_input") or event.get("input") or {}).get("command", ""))
    elif name == "grep":
        import re
        count = "-c" in args
        lines = open(args[-1]) if count else sys.stdin
        pattern = args[-2 if count else -1].replace(r"\|", "|" if "-i" in args else r"\|")
        matched = [line for line in lines if bool(re.search(pattern, line, re.I if "-i" in args else 0)) != ("-v" in args)]
        if count:
            print(len(matched))
        else:
            sys.stdout.writelines(matched)
        return int(not matched)


def run(name, args):
    if name == "git":
        return git(args)
    if name == "ps":
        if args == ["-A", "-o", "pid=,ppid=,time="]:
            print("1 0 0:00.01")
    elif name == "make":
        print("make: *** No rule to make target 'check'.  Stop.", file=sys.stderr)
        return 2
    elif name == "xcodebuild":
        if args == ["test"]:
            print("1 passed")
        else:
            print("built")
            return 17
    elif name == "swift":
        print(*args)
    elif name == "launchctl" and args == ["getenv", "SSH_AUTH_SOCK"]:
        print(os.path.join(os.environ["HOME"], "agent"))
    elif name in ("launchctl", "osascript", "herdr", "codegraph", "ccwuji"):
        return 1
    else:
        return shell_tool(name, args)


if __name__ == "__main__":
    with open(sys.argv[0] + ".calls", "a") as log:
        print(repr(sys.argv[1:]), file=log)
    sys.exit(run(os.path.basename(sys.argv[0]), sys.argv[1:]))
