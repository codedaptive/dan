import os

from orc_git_refusal import orc_git_refusal                      # the orchestrator's git rm, mv and worktree writes
from zone_guard.config import CT_HOME, ORC_ZONE, PKG_ROUTE, SWT
from zone_guard.deny import deny
from zone_guard.docs_files_refusal import docs_files_refusal
from zone_guard.holds_zone import holds_zone
from zone_guard.in_lane_scratch import in_lane_scratch
from zone_guard.lane_session import lane_session
from zone_guard.manifest import manifest
from zone_guard.option_aliases import option_aliases
from zone_guard.orc_only import orc_only
from zone_guard.path_args import path_args
from zone_guard.r1_others import r1_others
from zone_guard.refuse_scratch_commit import refuse_scratch_commit
from zone_guard.refuses_write import refuses_write
from zone_guard.resolve import resolve
from zone_guard.scratch_folders import scratch_folders
from zone_guard.shell_rewrites import shell_rewrites
from zone_guard.workshop_refusal import workshop_refusal
from zone_guard.zone_ref_move import zone_ref_move


def check_git(args, cwd, envs=None):
    gcwd, i, c_values = cwd, 0, []
    # Folders git may act on besides gcwd, for where and R-1: --git-dir/--work-tree and
    # GIT_DIR/GIT_WORK_TREE (R-1 judges r1_others, which adds three more variables).
    others = [v for k, v in (envs or {}).items() if k in ("GIT_DIR", "GIT_WORK_TREE")]
    while i < len(args) and args[i].startswith("-"):
        a = args[i]
        if a == "-C" and i + 1 < len(args):
            c_values.append(args[i + 1])
            gcwd = None if "$" in args[i + 1] else resolve(args[i + 1], gcwd or SWT); i += 2; continue
        if a in ("--git-dir", "--work-tree") and i + 1 < len(args):
            others.append(args[i + 1]); i += 2; continue
        if a.startswith("--git-dir=") or a.startswith("--work-tree="):
            others.append(a.split("=", 1)[1]); i += 1; continue
        if a in ("-c", "--namespace", "--exec-path", "--config-env", "--attr-source"):
            i += 2; continue
        i += 1
    if i >= len(args):
        return
    # alias.NAME=VALUE from -c and --config-env, which git applies before the clone's config
    aliases = option_aliases(args[:i], envs or {})[0]
    # Ruling R-1: a lane's work reaches exchange only from its worktree, through
    # push-up. A clone in the lane's scratchpad or ledger is the lane's own to
    # edit, so a commit or push from it would carry edits around the zone.
    # Covered: -C, --git-dir/--work-tree, and GIT_DIR, GIT_WORK_TREE, GIT_COMMON_DIR,
    # GIT_OBJECT_DIRECTORY and GIT_INDEX_FILE set on the command or by `env` (r1_others),
    # judged at each folder a glob or brace pair in them expands to (scratch_folders; one
    # matching nothing as written, and one past brace_words' limit or glob_matches' caps
    # taken as a scratch folder for R-1, the add, rm and mv check below still judging the
    # command); aliases from -c, --config-env or the config as the command reads it, an
    # expansion's own global options skipped (refuse_scratch_commit), the config left
    # unread when one of those folder words is one the shell rewrites (shell_rewrites),
    # where any name not an alias from -c or --config-env and not a git builtin is
    # refused; and git run through a wrapper such as xargs or find -exec, which
    # strip_prefix unwraps to the git command it runs. The folder git starts in from `cd`
    # or `env -C` comes as cwd from check_command: a glob or brace pair in it that names
    # one folder is expanded to it, one matching nothing leaves the folder as it was, and
    # several folders or more than the guard reads are refused in a lane, else unknown
    # (cd_folder, cd_move). Only R-1 sees the expansions and the three variables
    # r1_others adds:
    # orc_git_refusal and zone_ref_move read gcwd and where. Accepted fail-open, like the
    # guard's other checks: a folder from a variable (`cd $S`, `-C "$S"`), and an
    # `export`ed GIT_DIR or any other of those variables. Other ways to make or move
    # commits (merge, cherry-pick, commit-tree, send-pack, a pull from the clone
    # into the worktree) are outside R-1's text and not refused here; in a lane
    # session zone_ref_move still refuses a send-pack (judged as push) that moves
    # a zone ref. An unwalled whole-repo lane is not
    # checked for R-1, nor is the orchestrator, judged by orc_git_refusal below instead.
    # For the orchestrator SWT is "", so with gcwd None (a variable -C or cd) where[0] is "";
    # the orc_* helpers take gcwd None as an unknown folder and pass, never resolving it.
    where = [gcwd or SWT] + [resolve(o, gcwd or SWT) for o in others if "$" not in o]
    if ORC_ZONE:   # D587: rm, mv and the worktree writes, in or on a code package folder
        _workshop_paths(args[i], args[i + 1:], gcwd)
        why = orc_git_refusal(args[i], args[i + 1:], gcwd, where, manifest(), str(CT_HOME))
        if why:
            deny(why)
        return
    if lane_session():   # a zone ref moved, deleted or repointed (zone_ref_move names its limits); else on to R-1
        zone_ref_move(args, where[0], aliases, envs or {})
    if not orc_only():
        r1 = r1_others(others, envs or {})
        runs_in, folders, blind = scratch_folders(cwd, c_values, r1, SWT)
        scratch = any(in_lane_scratch(w) for w in folders)
        if blind or scratch:
            readable = not any(shell_rewrites(w) for w in c_values + r1)
            refuse_scratch_commit(args, i, runs_in, aliases, envs or {}, readable)
        if scratch:
            return
    if args[i] not in ("add", "rm", "mv"):
        return
    sub, rest = args[i], args[i + 1:]
    _workshop_paths(sub, rest, gcwd)
    for a, p in _paths(rest, gcwd):
        # Only add, rm and mv reach this loop (the return above), so the two checks below
        # never fire today; they matter only if restore or checkout is added to that list.
        if sub == "checkout" and "--" not in rest and not os.path.exists(p):
            continue   # a branch, not a path
        if sub in ("restore", "checkout"):
            continue   # undoing a change to a committed state is always fine
        if not os.path.isfile(p) and holds_zone(p):
            continue
        if refuses_write(p):
            deny(f"git {sub} on `{a}`")


def _paths(rest, gcwd):
    """The paths an add, rm or mv names, each as (the word, the path resolved against gcwd): the words after `--`,
    else path_args' words, less ".", ":/", "-A", a pathspec magic (":"), a variable ("$"), and a relative word when
    gcwd is unknown."""
    after_dd = rest[rest.index("--") + 1:] if "--" in rest else None
    for a in after_dd if after_dd is not None else path_args(rest):
        if a in (".", ":/", "-A") or a.startswith(":") or a.startswith("$"):
            continue
        if gcwd is None and not os.path.isabs(a):
            continue
        yield a, resolve(a, gcwd)


def _workshop_paths(sub, rest, gcwd):
    """Refuse an add, rm or mv that names a workshop file (workshop_refusal), in every session but the designer's and
    the docs seat's, or a SPEC or INTERFACE file in a request folder (docs_files_refusal), in every session but the
    docs seat's and the designer's."""
    if sub not in ("add", "rm", "mv"):
        return
    for _, p in _paths(rest, gcwd):
        why = workshop_refusal(p) or docs_files_refusal(p)
        if why:
            deny(f"{PKG_ROUTE}git {sub} on {why}")
