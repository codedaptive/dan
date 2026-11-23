import os
import re

from command_words import command_words
from git_folder import git_folder
from harness_guard.in_harness import in_harness
from harness_guard.resolve import resolve
from redirects import redirects

# A write verb at the start of a word. Redirects are not among them: redirects() reads a word that starts with a
# redirect operator (after an optional fd number or `&`); a `>` later in a word is not read as a redirect.
_WRITES = re.compile(r"(?<![^\s;&|(])(?:(?P<git>git\s+(?:-C\s+\S+\s+)*(?:commit|add|push|checkout|reset|restore|rm|"
                     r"mv|merge|rebase|stash|apply|am|cherry-pick|switch|branch|tag|worktree))|(?P<ln>ln)|tee|cp|mv|"
                     r"rm|rmdir|install|touch|mkdir|chmod|truncate|sed\s+(?:-[a-zA-Z]*\s+)*-i|perl\s+-[a-z]*i)(?=\s|$)")
_PATHS = re.compile(r"""(?:^|[\s='"(>])((?:~|/)[^\s'";|&<>()]+)""")
_OUTPUT = re.compile(r"-o(.+)|--output=(.*)")


_TOOLS = {"codeteam", "codeteam2", "codeteam-land", "watch-agent", "zone-tool", "codeteam-slot", "codeteam-statusline",
         "make", "cd"}


def part_target(words, folder, roots):
    """The harness path one part of a Bash command writes to, or None. Its redirects come first: each file a redirect
    writes is checked against `folder`, the folder the part runs in (the session's cwd, or that of a `cd` before it,
    as part_folders follows them), whatever the part runs. Then the part's plain words, its words apart from its
    redirects, so a redirect never makes them write targets. A part that runs one of codeteam's own tools (say, watch,
    push-up, watch-agent, zone-tool...) is how a team uses the harness, not a change to it, so its arguments (the
    manifest path, a message's words) are never read as writes. A write runs in `folder`, or a git `-C <dir>` in its
    place. A `git archive` writes the file its -o/--output names, resolved against where it runs. Any other part
    writes only when _WRITES matches its plain words, and then an argument that names a harness path is refused: an
    absolute or `~` path, or a relative word that is not an option, resolved against where the write runs. The
    folder it runs in is refused too when the write lands there whatever its arguments: a git write (commit, add,
    push...), or an `ln` given one target, which links into it. The program a part runs is not what it writes
    either: `~/.local/bin/uv pip install --python <venv>/bin/python` writes into the venv (aimodel #4644)."""
    plain, targets = redirects(words)
    hit = next((t for t in targets if in_harness(resolve(t, folder), roots)), None)
    plain = command_words(plain)
    if hit or not plain or os.path.basename(plain[0]) in _TOOLS:
        return hit
    where = git_folder(plain, folder, resolve)
    writes = list(_WRITES.finditer(" ".join(plain)))
    args = [w for w in plain[1:] if not w.startswith("-")]
    named = _archive_outputs(plain)
    if writes:
        named += [m.group(1) for m in _PATHS.finditer(" ".join(plain[1:]))]
        if any(m["git"] or (m["ln"] and len(args) == 1) for m in writes):
            named.append(where)                                  # before the plain words, so a refusal names it
        named += args
    return next((p for p in named if in_harness(resolve(p, where), roots)), None)


def _archive_outputs(words):
    """The files a `git archive` among `words` writes (`-o F`, `-oF`, `--output F`, `--output=F`); [] for any other
    command. Leading `-C <dir>` and `-c <key=value>` pairs are skipped to find the git verb."""
    if os.path.basename(words[0]) != "git":
        return []
    i = 1
    while i + 1 < len(words) and words[i] in ("-C", "-c"):
        i += 2
    if words[i:i + 1] != ["archive"]:
        return []
    rest = words[i + 1:]
    outs = []
    for word, after in zip(rest, rest[1:] + [""]):
        m = _OUTPUT.fullmatch(word)
        outs.append(after if word in ("-o", "--output") else m and (m[1] or m[2]))
    return [o for o in outs if o]
