import os
import shlex
import subprocess

from orc_git_refusal import orc_git_refusal                      # the orchestrator's git rm, mv and worktree writes
from zone_guard.config import CT_HOME, ORC_ZONE, SWT
from zone_guard.deny import deny
from zone_guard.holds_zone import holds_zone
from zone_guard.in_lane_scratch import in_lane_scratch
from zone_guard.lane_session import lane_session
from zone_guard.manifest import manifest
from zone_guard.option_aliases import option_aliases
from zone_guard.orc_only import orc_only
from zone_guard.path_args import path_args
from zone_guard.refuses_write import refuses_write
from zone_guard.resolve import resolve
from zone_guard.zone_ref_move import zone_ref_move


def check_git(args, cwd, envs=None):
    gcwd, i = cwd, 0
    # Folders git may act on besides gcwd: --git-dir/--work-tree and GIT_DIR/GIT_WORK_TREE.
    others = [v for k, v in (envs or {}).items() if k in ("GIT_DIR", "GIT_WORK_TREE")]
    while i < len(args) and args[i].startswith("-"):
        a = args[i]
        if a == "-C" and i + 1 < len(args):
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
    # Covered: -C, --git-dir/--work-tree, GIT_DIR/GIT_WORK_TREE set on the command
    # or by `env` (with env -C), aliases from -c, --config-env or the clone's
    # config, and git run through a wrapper such as xargs or find -exec, which
    # strip_prefix unwraps to the git command it runs. Accepted fail-open, like the
    # guard's other checks: a folder from a variable (`cd $S`, `-C "$S"`), an
    # `export`ed GIT_DIR. Other ways to make or move
    # commits (merge, cherry-pick, commit-tree, send-pack, a pull from the clone
    # into the worktree) are outside R-1's text and not refused here; in a lane
    # session zone_ref_move still refuses a send-pack (judged as push) that moves
    # a zone ref. An unwalled whole-repo lane is not
    # checked for R-1, nor is the orchestrator, judged by orc_git_refusal below instead.
    # For the orchestrator SWT is "", so with gcwd None (a variable -C or cd) where[0] is "";
    # the orc_* helpers take gcwd None as an unknown folder and pass, never resolving it.
    where = [gcwd or SWT] + [resolve(o, gcwd or SWT) for o in others if "$" not in o]
    if ORC_ZONE:   # D587: rm, mv and the worktree writes, in or on a code package folder
        why = orc_git_refusal(args[i], args[i + 1:], gcwd, where, manifest(), str(CT_HOME))
        if why:
            deny(why)
        return
    if lane_session():   # a zone ref moved, deleted or repointed (zone_ref_move names its limits); else on to R-1
        zone_ref_move(args, where[0], aliases, envs or {})
    if not orc_only() and any(in_lane_scratch(w) for w in where):
        sub = args[i]
        if sub == "config":
            # The hook sees `git config alias.ci commit && git ci` before the config
            # exists, so the alias is refused where it is set.
            rest = args[i + 1:]
            for j, k in enumerate(rest):
                if k.lower().startswith("alias.") and j + 1 < len(rest):
                    aliases[k[6:].lower()] = rest[j + 1]
                    sub = k[6:]
                    break
            else:
                return
        for _ in range(5):   # an alias may name another alias
            if sub in ("commit", "push"):
                deny(f"git {args[i]} from a repository in the lane's scratchpad or ledger (ruling R-1: "
                     "work reaches exchange only from the lane's worktree, through push-up)")
            exp = aliases.get(sub.lower())
            if exp is None:
                r = subprocess.run(["git", "-C", str(where[0]), "config", "--get", f"alias.{sub}"],
                                   capture_output=True, text=True)
                exp = r.stdout.strip() if r.returncode == 0 else None
            if not exp:
                break
            if exp.startswith("!"):
                deny(f"git alias `{sub}` runs a shell command in a repository in the lane's scratchpad or "
                     "ledger (ruling R-1: no commit or push from there)")
            try:
                sub = shlex.split(exp)[0]
            except (ValueError, IndexError):
                break
        return
    if args[i] not in ("add", "rm", "mv"):
        return
    sub, rest = args[i], args[i + 1:]
    after_dd = rest[rest.index("--") + 1:] if "--" in rest else None
    cands = after_dd if after_dd is not None else path_args(rest)
    for a in cands:
        if a in (".", ":/", "-A") or a.startswith(":") or a.startswith("$"):
            continue
        if gcwd is None and not os.path.isabs(a):
            continue
        p = resolve(a, gcwd)
        # Only add, rm and mv reach this loop (the return above), so the two checks below
        # never fire today; they matter only if restore or checkout is added to that list.
        if sub == "checkout" and after_dd is None and not os.path.exists(p):
            continue   # a branch, not a path
        if sub in ("restore", "checkout"):
            continue   # undoing a change to a committed state is always fine
        if not os.path.isfile(p) and holds_zone(p):
            continue
        if refuses_write(p):
            deny(f"git {sub} on `{a}`")
