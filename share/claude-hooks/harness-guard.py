#!/usr/bin/env python3
"""PreToolUse (global): a team session never changes the harness (Bob, 2026-10-30).

The harness is what runs the teams, not any team's product: codeteam itself, the agent catalog, each team's role
files, Claude home and v2 state, Claude Code's own settings, and herdr's config. Teams were spending their time
"fixing" it, and one session changed the global model for everything. This hook refuses a write there from any
session codeteam started (CODETEAM_MANIFEST set), except team-codeteam's, whose product the harness is.
Reads are always fine. Sessions outside codeteam (Bob's own) are never touched.

Covers Edit, Write, MultiEdit and NotebookEdit by path, and Bash commands that write (a redirect, tee, cp, mv, rm, ln,
sed -i, git commit/add/push/checkout/reset...) and either name a harness path or run in a harness folder. A write runs
in its git command's `-C <dir>` when given, else in the folder of the latest `cd <dir>` earlier in the same command,
else in the session's cwd.
"""
import json
import os
import re
import sys
from pathlib import Path

HOME = Path.home()
MANIFEST = os.environ.get("CODETEAM_MANIFEST", "")
CT_HOME = Path(os.environ.get("CODETEAM_HOME", str(HOME / "devlop" / "codeteam")))


def team_root():
    """~/devlop/team-<product>, from the manifest's worktree_root, else from the session's folders."""
    try:
        import tomllib
        m = tomllib.loads(Path(MANIFEST).read_text())
        root = m.get("worktree_root")
        if root:
            return Path(os.path.expanduser(root)).resolve()
        return (HOME / "devlop" / f"team-{m.get('product', '')}").resolve()
    except Exception:
        return None


def harness_roots():
    roots = [CT_HOME, HOME / "dev_docs" / "simple-machines-docs" / "shared" / "agent_catalog",
             HOME / ".claude.json", HOME / ".claude" / "settings.json", HOME / ".claude" / "settings.local.json",
             HOME / ".claude" / "CLAUDE.md", HOME / ".claude" / "agents", HOME / ".claude" / "rules",
             HOME / ".claude" / "skills", HOME / ".claude" / "plugins", HOME / ".claude" / "hooks",
             HOME / ".config" / "herdr", HOME / ".config" / "cliproxy-home", HOME / ".local" / "bin"]
    tr = team_root()
    if tr:
        roots += [tr / "team" / "roles", tr / "team" / "claude", tr / "team" / "v2", tr / "team" / "launch",
                  tr / "team" / "HALTED", tr / "team" / "team.json"]
    out = []
    for r in roots:
        try:
            out.append(str(Path(r).resolve()))
        except OSError:
            out.append(str(r))
    return out


def resolve(p, cwd):
    p = os.path.expanduser(str(p))
    if not os.path.isabs(p):
        p = os.path.join(cwd or os.getcwd(), p)
    return os.path.realpath(os.path.normpath(p))


def in_harness(p, roots):
    return any(p == r or p.startswith(r + "/") for r in roots)


WRITES = re.compile(r"(^|[\s;&|(])(>>?|tee|cp|mv|rm|rmdir|ln|install|touch|mkdir|chmod|truncate|"
                    r"sed\s+(-[a-zA-Z]*\s+)*-i|perl\s+-[a-z]*i|git\s+(-C\s+\S+\s+)*(commit|add|push|checkout|reset|"
                    r"restore|rm|mv|merge|rebase|stash|apply|am|cherry-pick|switch|branch|tag|worktree))(\s|$)")
PATHS = re.compile(r"""(?:^|[\s='"(>])((?:~|/)[^\s'";|&<>()]+)""")


TOOLS = {"codeteam", "codeteam2", "codeteam-land", "watch-agent", "zone-tool", "codeteam-slot", "codeteam-statusline",
         "make", "cd"}
SEPARATORS = {";", "&&", "||", "|", "&", "|&"}


def segments(cmd):
    """The parts of a compound command, split where the shell splits it: a separator inside quotes (a finding's
    --what text quoting code, such as `a > b; c | d`) stays in its part (moot #3838, 2026-11-11). Unbalanced
    quotes: split on every separator, as before."""
    import shlex
    try:
        lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|")
        lex.whitespace_split = True
        lex.commenters = ""             # a mid-word '#' must not hide what follows (Nagatha, codeteam-jj #3849)
        tokens = list(lex)
    except ValueError:
        return [(seg, seg.split()) for seg in re.split(r"&&|\|\||;|\|", cmd)]
    out, words, raw = [], [], []
    for tok in tokens:
        if tok in SEPARATORS:
            out.append((" ".join(raw), words))
            words, raw = [], []
        else:
            words.append(tok)
            raw.append(shlex.quote(tok) if tok != tok.strip() or " " in tok else tok)
    out.append((" ".join(raw), words))
    return out


def deny(what):
    reason = (f"Refused: {what}. That is the harness (codeteam, the agent catalog, role files, Claude and herdr "
              f"settings), not your team's product. Don't change it, propose changes to it, or ask about it. If it "
              f"is wrong or missing, write one line in your status saying what, and carry on with the product. If it "
              f"truly blocks the product, say so in one line to your orchestrator; Bob fixes the harness.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    sys.exit(0)


def main():
    if not MANIFEST or Path(MANIFEST).stem == "codeteam":
        return
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    what = refusal(data.get("tool_name", ""), data.get("tool_input") or {}, data.get("cwd") or os.getcwd(),
                   harness_roots())
    if what:
        deny(what)


def refusal(tool, inp, cwd, roots):
    """What a tool call would change in the harness, as the refusal names it, or None."""
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        p = inp.get("file_path") or inp.get("notebook_path")
        return f"{tool} of `{p}`" if p and in_harness(resolve(p, cwd), roots) else None
    if tool == "Bash":
        hit = next((t for seg, words, folder in part_folders(inp.get("command") or "", cwd)
                    if (t := part_target(seg, words, folder, roots))), None)
        return f"a command that writes and names `{hit}`" if hit else None
    return None


def command_words(words):
    """One part's words from the program it runs on: its VAR=value prefixes dropped."""
    start = next((i for i, w in enumerate(words) if "=" not in w or w.startswith(("/", "~", "."))), len(words))
    return words[start:]


def part_folders(cmd, cwd):
    """Each part of a compound command with the folder it runs in: the session's cwd until a `cd <dir>` part, then
    that dir (resolved against the folder before it) for the parts after it. A `cd` with no dir (bare, or options
    only) goes to HOME, as the shell does; `cd -` (OLDPWD) is not tracked and leaves the folder as it is."""
    folder = cwd
    for seg, words in segments(cmd):
        yield seg, words, folder
        args = command_words(words)
        if not args or args[0] != "cd":
            continue
        dirs = [a for a in args[1:] if a == "-" or not a.startswith("-")]
        if not dirs:
            folder = str(HOME)
        elif dirs[-1] != "-":
            folder = resolve(dirs[-1], folder)


def git_folder(words, folder):
    """The folder a git command writes in: each leading `-C <dir>` in turn, resolved against the one before it.
    Any other command, or git without -C, runs in `folder`."""
    if not words or os.path.basename(words[0]) != "git":
        return folder
    i = 1
    while i + 1 < len(words) and words[i] == "-C":
        folder = resolve(words[i + 1], folder)
        i += 2
    return folder


def part_target(seg, words, folder, roots):
    """The harness path one part of a Bash command writes to, or None. A part that runs one of codeteam's own tools
    (say, watch, push-up, watch-agent, zone-tool...) is how a team uses the harness, not a change to it: its arguments
    (the manifest path, a message's words) are never read as writes. The program a part runs is not what it writes
    either: `~/.local/bin/uv pip install --python <venv>/bin/python` writes into the venv (aimodel #4644), so only the
    part's arguments and redirects can name a write target. The write runs where the part runs: `folder` (the
    session's cwd, or the latest `cd` before it), or a git `-C <dir>` in its place. An argument that names a harness
    path is refused: an absolute or `~` path, or a relative word (not an option; a leading `>` or `>>` dropped)
    resolved against where the write runs. A write that runs inside the harness is refused too."""
    words = command_words(words)
    if not words or os.path.basename(words[0]) in TOOLS or not WRITES.search(seg):
        return None
    where = git_folder(words, folder)
    named = [m.group(1) for m in PATHS.finditer(" ".join(words[1:]))] + [where]   # the folder before plain words,
    named += filter(None, (w.lstrip(">") for w in words[1:] if not w.startswith("-")))  # so a refusal names it
    return next((p for p in named if in_harness(resolve(p, where), roots)), None)


if __name__ == "__main__":
    main()
