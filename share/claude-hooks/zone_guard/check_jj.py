import os

from request_root import request_root
from zone_guard.config import CT_HOME, JJ_ROUTE, LANE, TEAM_ROOT
from zone_guard.denied import Denied
from zone_guard.deny import deny
from zone_guard.foreign_folder import foreign_folder
from zone_guard.jj_config_aliases import jj_config_aliases
from zone_guard.lane_session import lane_session
from zone_guard.manifest import manifest
from zone_guard.resolve import resolve
from zone_guard.zone_bookmark_move import zone_bookmark_move

# jj 0.47.1's global options that take a value (also as --opt=value; -R<path> and -R=<path> attached).
_JJ_VALUE_OPTIONS = {"-R", "--repository", "--at-operation", "--at-op", "--color", "--config", "--config-file"}
_JJ_JUDGED = {"diff", "log", "status", "st", "commit", "ci", "absorb", "resolve"}


def _jj_words(args):
    """(subcommand, the last -R/--repository value or None). jj takes global options after
    the subcommand too, so -R is looked for in every word."""
    sub, repo, i = "", None, 0
    while i < len(args):
        a = args[i]
        if a in _JJ_VALUE_OPTIONS:
            if a in ("-R", "--repository") and i + 1 < len(args):
                repo = args[i + 1]
            i += 2; continue
        if a.startswith("-R") and len(a) > 2:
            repo = a[2:].removeprefix("=")   # jj reads -R=<path> as <path>
        elif a.startswith("--repository="):
            repo = a.split("=", 1)[1]
        elif not sub and not a.startswith("-"):
            sub = a
        i += 1
    return sub, repo


def check_jj(args, cwd, folders):
    """In a lane session (an unwalled whole-repo lane's too), first refuse a jj bookmark command that can move a zone bookmark back
    or sideways, delete or rename it, or a `jj config set` of an alias that runs one, wherever it
    runs (zone_bookmark_move), and a command whose own --config or --config-file defines an alias
    that runs one (jj_config_aliases). Then, when `folders` (check_tool passes it for zoned and walled lanes), refuse
    the
    lead's jj commands (diff, log, status/st, commit/ci, absorb, resolve) in a folder that is not
    one of the lane's own. Only these are judged by folder: the v5.5 agent files give the lead
    these, and the seat-reserved ones (bookmark, workspace, rebase, git, squash, ...) run through
    the seat's commands and are not checked for it. The folder is the -R value resolved
    against cwd, else cwd; when it cannot be known (a variable or backtick in -R, or no cwd
    for a relative or missing -R) the command passes. Past that refusal, any jj absorb in a v5.5
    request folder (request_root, holding a .jj) is refused, whatever its flags: the lead absorbs
    through the seat's command `codeteam-land <manifest> absorb <request>` (SPEC-branch-flow-v5.5 §4 step 4);
    this needs the team root and lane, so a session without them is not judged on it.
    Not judged: aliases in jj's own config files (written with an editor,
    redefining a default alias such as st or b, or a file JJ_CONFIG names on the command), since this gets the
    command's words without its VAR= prefix."""
    if lane_session():
        refusal = zone_bookmark_move(args, _JJ_VALUE_OPTIONS) or jj_config_aliases(args, cwd, _JJ_VALUE_OPTIONS)
        if refusal:
            raise Denied(JJ_ROUTE + refusal)
    sub, repo = _jj_words(args)
    if not folders or sub not in _JJ_JUDGED:
        return
    if repo is not None and ("$" in repo or "`" in repo):
        return
    if cwd is None and (repo is None or not os.path.isabs(os.path.expanduser(repo))):
        return
    where = resolve(cwd if repo is None else repo, cwd)
    if foreign_folder(where):
        deny(f"jj {sub} in `{where}` (not one of this lane's folders)")
    if sub == "absorb" and TEAM_ROOT and LANE:
        root = request_root(where, str(TEAM_ROOT), LANE)
        if root is not None and (root / ".jj").is_dir():
            raise Denied(JJ_ROUTE + f"jj absorb in request folder `{root}` runs through the seat's command "
                         f"(codeteam-land), not as an agent command: run `{CT_HOME}/bin/codeteam-land {manifest()} "
                         f"absorb {root.name}`")
