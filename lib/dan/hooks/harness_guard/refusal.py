from dan.hooks.harness_guard.in_harness import in_harness
from dan.hooks.harness_guard.literal_text import literal_text
from dan.hooks.harness_guard.masked_substitutions import MASK
from dan.hooks.harness_guard.resolve import resolve
from dan.hooks.harness_guard.stand_ins import STAND_INS
from dan.hooks.patch_paths import patch_paths
from dan.hooks.tool_kind import tool_kind


def refusal(ctx, tool, inp, cwd, roots):
    """What a tool call would change in the harness, as the refusal names it, or None. A path holding one of the
    guard's stand-ins (STAND_INS), which resolve() would read as the character it stands for, is refused unread. A
    command is judged by bash_target; a word holding a masked substitution (MASK) is named as `$(...)`, as the command
    wrote it. Raises what bash_target raises (ValueError past inner_target's budget), which harness_guard/main.py
    refuses. An apply_patch is named by the first path on its headers that would be refused as a write."""
    kind = tool_kind(tool)
    if kind == "write":
        p = inp.get("file_path") or inp.get("notebook_path")
        return f"{tool} of `{p}`" if p and _writes_harness(ctx, p, cwd, roots) else None
    if kind == "patch":
        return next((f"apply_patch of `{p}`" for p in patch_paths(inp.get("command") or "")
                     if _writes_harness(ctx, p, cwd, roots)), None)
    if kind == "shell":
        from dan.hooks.harness_guard.bash_target import bash_target
        hit = bash_target(ctx, inp.get("command") or "", cwd, roots)
        if not hit:
            return None
        word, read = literal_text(hit[0]).replace(MASK, "$(...)"), hit[1]
        return (f"a command that writes and names `{word}`" if read else
                f"a command that writes where the guard cannot read `{word}`, so it may name the harness; write the "
                f"path out, or make the change with the Edit tool")
    return None


def _writes_harness(ctx, p, cwd, roots):
    return not set(STAND_INS.values()).isdisjoint(p) or in_harness(resolve(ctx, p, cwd), roots)
