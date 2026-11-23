from harness_guard.config import HOME
from harness_guard.in_harness import in_harness
from harness_guard.part_target import part_target
from harness_guard.resolve import resolve
from part_folders import part_folders
from redirects import redirects
from segments import segments


def refusal(tool, inp, cwd, roots):
    """What a tool call would change in the harness, as the refusal names it, or None."""
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        p = inp.get("file_path") or inp.get("notebook_path")
        return f"{tool} of `{p}`" if p and in_harness(resolve(p, cwd), roots) else None
    if tool == "Bash":
        hit = _bash_target(inp.get("command") or "", cwd, roots)
        return f"a command that writes and names `{hit}`" if hit else None
    return None


def _bash_target(command, cwd, roots):
    """The harness path the first part of `command` to write there names, or None. Each part is judged in the folder
    part_folders gives it, with the variables the assignments and `export`s before it on the command line set
    (_exports); one on the far side of a `|` or `&`, which bash runs in a subshell, is carried too, which can only
    over-refuse."""
    exported = {}
    for _, words, folder in part_folders(segments(command), cwd, str(HOME), resolve):
        if hit := part_target(words, folder, roots, exported):
            return hit
        exported.update(_exports(redirects(words)[0]))
    return None


def _exports(words):
    """The variables a part gives the parts after it: each of a part made only of NAME=VALUE words, which sets shell
    variables (carried as if exported: HOME already is, and for git's variables carrying one that is not can only
    over-refuse), and the NAME=VALUE words of an `export`, `declare -x` or `typeset -x` part (an `x` in any short
    option cluster, `-gx` included); {} for any other part. A NAME given without a value exports what the shell
    already holds, which the guard cannot see."""
    if assigned := _assignments(words):
        return assigned
    if not _exporting(words):
        return {}
    pairs = (w.partition("=") for w in words[1:])
    return {name: value for name, eq, value in pairs if eq and name.isidentifier()}


def _assignments(words):
    """The NAME=VALUE pairs of a part made only of such words; {} for any other part."""
    pairs = [w.partition("=") for w in words]
    if not all(eq and name.isidentifier() for name, eq, _ in pairs):
        return {}
    return {name: value for name, _, value in pairs}


def _exporting(words):
    """Whether `words` run `export`, or `declare`/`typeset` with an `x` among their options."""
    return words[:1] == ["export"] or (words[:1] in (["declare"], ["typeset"])
                                       and any("x" in w for w in words[1:] if w[:1] == "-"))
