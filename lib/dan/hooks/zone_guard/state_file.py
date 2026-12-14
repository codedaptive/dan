from pathlib import Path


# ---------------------------------------------------------------- context and compaction


def state_file(ctx):
    if ctx.LANE_DIR:
        return ctx.LANE_DIR / "ledger" / "ctx-state.json"
    return ctx.CT_HOME / "run" / "ctx" / f"{Path(ctx.expand(ctx.env.get('CODETEAM_MANIFEST', 'x'))).stem}-{ctx.LANE}.json"
