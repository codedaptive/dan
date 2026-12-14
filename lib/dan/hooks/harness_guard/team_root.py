from pathlib import Path


def team_root(ctx):
    """~/devlop/team-<product>, from the manifest's worktree_root, else from its product; None on any error."""
    try:
        m = ctx.ports.files.read_manifest(ctx.MANIFEST)
        root = m.get("worktree_root")
        if root:
            return ctx.resolved(Path(ctx.expand(root)))
        return ctx.resolved(ctx.HOME / 'devlop' / f"team-{m.get('product', '')}")
    except Exception:
        return None
