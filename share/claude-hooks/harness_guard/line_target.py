import os
from collections import ChainMap

from harness_guard.config import HOME
from harness_guard.inner_target import inner_target
from harness_guard.line_literal import line_literal
from harness_guard.literal_text import literal_text
from harness_guard.masked_substitutions import masked_substitutions
from harness_guard.resolve import resolve
from part_folders import part_folders
from segments import segments


def line_target(lines, folder, roots, envs, part_target):
    """What the first of `lines` (the command lines a part hands to an inner shell: env -S, sudo -s, sh -c, a runner)
    to write in the harness writes there, each judged as a command run in `folder`, its parts in the folders its cds
    move them to, given the variables `envs` over the hook's environment; each part by `part_target`, passed in by
    part_target.py, which calls this. Each line is read as line_literal gives it (protected by its own quotes, its `$`
    and backticks real) with its command substitutions masked (masked_substitutions); then their inner commands are
    judged under `folder` and each folder a part ran in (inner_target), as a tool call's are."""
    variables = ChainMap(envs, os.environ)
    for line in lines:
        masked, inners = masked_substitutions(literal_text(line))
        judged = [(folder, envs)]
        for _, words, where in part_folders(segments(line_literal(masked)), folder, str(HOME), resolve, variables):
            judged.append((where, envs))
            if t := part_target(words, where, roots, envs):
                return t
        if t := inner_target(inners, judged, roots):
            return t
    return None
