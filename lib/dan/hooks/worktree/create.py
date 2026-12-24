"""WorktreeCreate (global): where agent worktrees go.

Team sessions (the repo is a bare store under ~/devlop/.repos, or the session runs
under ~/devlop/team-*): <parent of the session's worktree>/requests/<name>, so for a
lane ~/devlop/team-<x>/workcrews/<lane>/requests/<name>. Claude Code's default
(<repo>/.claude/worktrees) put them inside the store: 88 worktrees, 118 GB on
2026-10-21. Everything else: Claude Code's default place, <toplevel>/.claude/worktrees/<name>.
Same branch name (worktree-<name>), from the session's HEAD. Prints only the path."""
from dan.paths.env_name import env_name
from dan.paths.program_name import program_name
from dan.paths.worktree import worktree_team
import json
from pathlib import Path
from dan.model.errors import GitError, ProcessError


def create(ctx, data):
    name = str(data.get("name") or "").strip().replace("/", "-")
    cwd = data.get("cwd") or ctx.cwd
    if not name:
        raise SystemExit("worktree-create: no name in the hook input")
    manifest = ctx.MANIFEST
    if manifest and ctx.ports.files.exists(manifest):
        try:
            landing = (ctx.ports.files.read_manifest(manifest, binary=True).get("land") or {}).get("enabled")
        except (OSError, ValueError):
            landing = False
        if landing:
            zone = ctx.env.get(env_name("CODETEAM_SESSION")) or "orc"
            result = ctx.ports.proc.run([str(ctx.root / "bin/codeteam-land"), manifest, "wo-cut", zone, name,
                                   "--staff-as-orc"], env=ctx.env)
            if result.returncode:
                ctx.stderr.write(result.error_text())
                raise SystemExit(f"worktree-create: {program_name('codeteam-land')} wo-cut {zone} {name} failed")
            return result.text().strip().splitlines()[-1]
    try:
        top = ctx.ports.git.root(cwd)
    except GitError:
        raise SystemExit(f"worktree-create: {cwd} is not in a git worktree") from None
    common = Path(ctx.ports.git.git_dir(cwd, common=True))
    team = str(common).startswith(str(ctx.HOME / "devlop/.repos")) or (
        ctx.ports.files.realpath(top).startswith(str(ctx.HOME / "devlop")) and "/team-" in top)
    base = Path(top).parent
    if base.name == "requests":
        base = base.parent
    dest = (base / "requests" / name) if team else (Path(top) / ".claude" / "worktrees" / name)
    ctx.ports.files.ensure_folder(dest.parent)
    try:
        head = ctx.ports.git.resolve(cwd)
    except GitError:
        head = ""
    try:
        ctx.ports.git.add_worktree(top, str(dest), head, branch=f"worktree-{name}")
    except GitError as e:
        ctx.stderr.write(e.stderr.decode(errors="replace"))
        raise SystemExit(f"worktree-create: git worktree add failed for {dest}") from None
    mark = common / "worktree-hook"
    ctx.ports.files.ensure_folder(mark)
    ctx.ports.files.write(mark / name, head + "\n")
    zone = ctx.env.get(env_name("CODETEAM_ZONE"), "")
    if team and ((zone not in ("", ".") and ctx.env.get("MOOT_SWIFT_XCODE") == "1")
                 or ctx.env.get(env_name("CODETEAM_WARM")) == "1"):
        _warm(ctx, dest)
    return dest


def _warm(ctx, dest):
    """Pass the held lock to the detached warmer. Publish its holder before closing our copy."""
    log = dest.parent / f"warm-{dest.name}.log"
    try:
        gd = ctx.ports.git.git_dir(str(dest))
        token = ctx.ports.files.lock(Path(gd) / "codeteam-warm.lock", mode=0o644)
        try:
            pid = ctx.ports.proc.spawn_detached([ctx.python, str(ctx.root / "bin/worktree-warm"),
                                           str(dest), str(log)], pass_fds=(ctx.ports.files.lock_descriptor(token),),
                                          env=dict(ctx.env, **{env_name("CODETEAM_WARMING"): "1"}))
            try:
                rec_team = worktree_team(dest)
                row = {"pid": pid, "team": rec_team, "session": ctx.env.get(env_name("CODETEAM_SESSION")) or None,
                       "worktree": str(dest), "tool": "warm", "since": int(ctx.ports.clock.now())}
                ctx.ports.files.write_locked(token, json.dumps(row) + "\n")
            except Exception:
                pass
        finally:
            ctx.ports.files.unlock(token)
    except (OSError, GitError, ProcessError) as error:
        ctx.stderr.write(f"worktree-create: warm not started ({error}); the worktree is usable, unwarmed\n")
