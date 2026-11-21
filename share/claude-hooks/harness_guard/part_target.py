import os
import re

from command_words import command_words
from git_folder import git_folder
from harness_guard.in_harness import in_harness
from harness_guard.resolve import resolve
from redirects import redirects

_WRITES = re.compile(r"(^|[\s;&|(])(>>?|tee|cp|mv|rm|rmdir|ln|install|touch|mkdir|chmod|truncate|"
                    r"sed\s+(-[a-zA-Z]*\s+)*-i|perl\s+-[a-z]*i|git\s+(-C\s+\S+\s+)*(commit|add|push|checkout|reset|"
                    r"restore|rm|mv|merge|rebase|stash|apply|am|cherry-pick|switch|branch|tag|worktree))(\s|$)")
_PATHS = re.compile(r"""(?:^|[\s='"(>])((?:~|/)[^\s'";|&<>()]+)""")


_TOOLS = {"codeteam", "codeteam2", "codeteam-land", "watch-agent", "zone-tool", "codeteam-slot", "codeteam-statusline",
         "make", "cd"}


def part_target(seg, words, folder, roots):
    """The harness path one part of a Bash command writes to, or None. Its redirects come first: each file a redirect
    writes is checked against `folder`, the folder the part runs in (the session's cwd, or that of a `cd` before it,
    as part_folders follows them), whatever the part runs. Then the part's other words: a part that runs one of
    codeteam's own tools (say, watch, push-up, watch-agent, zone-tool...) is how a team uses the harness, not a change
    to it, so its arguments (the manifest path, a message's words) are never read as writes, nor are those of a part
    _WRITES does not match. The program a part runs is not what it writes either: `~/.local/bin/uv pip install --python
    <venv>/bin/python` writes into the venv (aimodel #4644). A write runs in `folder`, or a git `-C <dir>` in its
    place; an argument that names a harness path is refused (an absolute or `~` path, or a relative word that is not
    an option, resolved against where the write runs), and so is a write that runs inside the harness."""
    plain, targets = redirects(words)
    hit = next((t for t in targets if in_harness(resolve(t, folder), roots)), None)
    plain = command_words(plain)
    if hit or not plain or os.path.basename(plain[0]) in _TOOLS or not _WRITES.search(seg):
        return hit
    where = git_folder(plain, folder, resolve)
    named = [m.group(1) for m in _PATHS.finditer(" ".join(plain[1:]))] + [where]   # the folder before plain words,
    named += (w for w in plain[1:] if not w.startswith("-"))                     # so a refusal names it
    return next((p for p in named if in_harness(resolve(p, where), roots)), None)
