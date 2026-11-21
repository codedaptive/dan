from harness_guard.config import HOME
from harness_guard.in_harness import in_harness
from harness_guard.part_target import part_target
from harness_guard.resolve import resolve
from part_folders import part_folders
from segments import segments


def refusal(tool, inp, cwd, roots):
    """What a tool call would change in the harness, as the refusal names it, or None."""
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        p = inp.get("file_path") or inp.get("notebook_path")
        return f"{tool} of `{p}`" if p and in_harness(resolve(p, cwd), roots) else None
    if tool == "Bash":
        hit = next((t for seg, words, folder
                    in part_folders(segments(inp.get("command") or ""), cwd, str(HOME), resolve)
                    if (t := part_target(seg, words, folder, roots))), None)
        return f"a command that writes and names `{hit}`" if hit else None
    return None
