from functools import partial
from collections import ChainMap


from dan.hooks.harness_guard.inner_target import inner_target
from dan.hooks.harness_guard.line_literal import line_literal
from dan.hooks.harness_guard.literal_text import literal_text
from dan.hooks.harness_guard.masked_substitutions import masked_substitutions
from dan.hooks.harness_guard.resolve import resolve
from dan.hooks.words.part_folders import part_folders
from dan.hooks.words.segments import segments


def line_target(ctx, lines, folder, roots, envs, part_target):
    """What the first of `lines` (the command lines a part hands to an inner shell: env -S, sudo -s, sh -c, a runner)
    to write in the harness writes there, each judged as a command run in `folder`, its parts in the folders its cds
    move them to, given the variables `envs` over the hook's environment; each part by `part_target`, passed in by
    part_target.py, which calls this. Each line is read as line_literal gives it (protected by its own quotes, its `$`
    and backticks real) with its command substitutions masked (masked_substitutions); then their inner commands are
    judged under `folder` and each folder a part ran in (inner_target), as a tool call's are."""
    variables = ChainMap(envs, ctx.env)
    for line in lines:
        masked, inners = masked_substitutions(literal_text(line))
        judged = [(folder, envs)]
        parts = segments(line_literal(masked))
        folders = part_folders(parts, folder, str(ctx.HOME), partial(resolve, ctx), variables)
        for (_, words, sep), (_, _, where) in zip(parts, folders, strict=True):
            judged.append((where, envs))
            if t := part_target(words, where, roots, envs, piped=sep in ("|", "|&")):
                return t
        if t := inner_target(ctx, inners, judged, roots):
            return t
    return None
